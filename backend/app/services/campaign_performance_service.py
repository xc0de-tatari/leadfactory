"""Kampagnen-Performance, Open-Score, Auto-Reply & Blacklist-Erkennung."""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import List, Optional

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.email_campaign import EmailCampaign, EmailCampaignStep
from app.models.email_queue import (
    EmailCampaignEnrollment,
    EmailOutbox,
    EnrollmentStatus,
    OutboxStatus,
)
from app.models.email_suppression import EmailSuppression, SuppressionReason
from app.models.lead import Lead, LeadStatus
from app.services.campaign_service import get_campaign_stats, load_campaign

AUTO_REPLY_RE = re.compile(
    r"(out\s*of\s*office|automatic\s+reply|auto[-\s]?reply|abwesenheit|"
    r"automatische\s+antwort|vacation\s+reply|away\s+from\s+the\s+office|"
    r"nicht\s+im\s+büro|nicht\s+erreichbar)",
    re.I,
)
BOUNCE_RE = re.compile(
    r"(bounce|undeliver|mailbox\s+full|user\s+unknown|550\s|553\s|"
    r"rejected|delivery\s+failed|mailer-daemon)",
    re.I,
)


def _recipient_email(lead: Lead) -> Optional[str]:
    return (lead.contact_email or lead.email or "").strip().lower() or None


def compute_open_score(
    enrollment: EmailCampaignEnrollment,
    sent_count: int,
    total_steps: int,
) -> float:
    if enrollment.blacklisted_at or enrollment.auto_reply_at:
        return 5.0
    if enrollment.status in (EnrollmentStatus.BOUNCED, EnrollmentStatus.UNSUBSCRIBED):
        return 0.0
    score = 0.0
    if sent_count > 0:
        score += 35.0
    score += min(40.0, sent_count * 12.0)
    if total_steps > 0:
        score += min(25.0, (sent_count / max(total_steps, 1)) * 25.0)
    if enrollment.status == EnrollmentStatus.COMPLETED:
        score += 15.0
    return round(min(100.0, score), 1)


async def _suppressed_emails(db: AsyncSession, tenant_id: uuid.UUID) -> set[str]:
    rows = await db.execute(
        select(EmailSuppression.email).where(EmailSuppression.tenant_id == tenant_id)
    )
    return {e.lower() for e in rows.scalars().all() if e}


async def upsert_suppression(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    email: str,
    reason: SuppressionReason,
    lead_id: Optional[int] = None,
    campaign_id: Optional[int] = None,
    note: Optional[str] = None,
) -> EmailSuppression:
    norm = email.strip().lower()
    existing = await db.execute(
        select(EmailSuppression).where(
            EmailSuppression.tenant_id == tenant_id,
            EmailSuppression.email == norm,
        )
    )
    row = existing.scalar_one_or_none()
    if row:
        row.reason = reason
        if note:
            row.note = note
        if campaign_id and not row.campaign_id:
            row.campaign_id = campaign_id
        if lead_id and not row.lead_id:
            row.lead_id = lead_id
        return row
    row = EmailSuppression(
        tenant_id=tenant_id,
        email=norm,
        lead_id=lead_id,
        campaign_id=campaign_id,
        reason=reason,
        note=note,
        detected_at=datetime.utcnow(),
    )
    db.add(row)
    return row


async def blacklist_enrollment(
    db: AsyncSession,
    enrollment: EmailCampaignEnrollment,
    lead: Lead,
    *,
    reason: SuppressionReason,
    campaign_id: int,
    tenant_id: uuid.UUID,
    note: Optional[str] = None,
) -> None:
    email = _recipient_email(lead)
    if not email:
        return
    now = datetime.utcnow()
    enrollment.blacklisted_at = enrollment.blacklisted_at or now
    enrollment.status = EnrollmentStatus.SKIPPED
    enrollment.next_send_at = None
    enrollment.open_score = compute_open_score(enrollment, 0, 0)
    await upsert_suppression(
        db,
        tenant_id=tenant_id,
        email=email,
        reason=reason,
        lead_id=lead.id,
        campaign_id=campaign_id,
        note=note,
    )
    await db.execute(
        update(EmailOutbox)
        .where(
            EmailOutbox.enrollment_id == enrollment.id,
            EmailOutbox.status == OutboxStatus.PENDING,
        )
        .values(status=OutboxStatus.CANCELLED)
    )


def _classify_error(msg: Optional[str]) -> Optional[str]:
    if not msg:
        return None
    if AUTO_REPLY_RE.search(msg):
        return "auto_reply"
    if BOUNCE_RE.search(msg):
        return "bounce"
    return None


async def scan_campaign_signals(
    db: AsyncSession,
    campaign: EmailCampaign,
    tenant_id: uuid.UUID,
) -> dict:
    """Heuristische Erkennung aus Fehlermeldungen und Lead-Status."""
    from app.services.outreach_rules_service import classify_message, get_classifiers_for_tenant
    from app.services.workspace_settings_service import get_or_create_settings

    ws = await get_or_create_settings(db, tenant_id, "")
    auto_re, bounce_re, bl_email, bl_domain = await get_classifiers_for_tenant(db, tenant_id)

    total_steps = len(campaign.steps or [])
    auto_n = bounce_n = dnc_n = 0

    failed_outbox = await db.execute(
        select(EmailOutbox)
        .where(
            EmailOutbox.campaign_id == campaign.id,
            EmailOutbox.status == OutboxStatus.FAILED,
            EmailOutbox.error_message.isnot(None),
        )
        .limit(500)
    )
    failed_list = list(failed_outbox.scalars().all())
    enrollment_ids = {o.enrollment_id for o in failed_list}
    enroll_map: dict[int, EmailCampaignEnrollment] = {}
    lead_map: dict[int, Lead] = {}
    if enrollment_ids:
        er = await db.execute(
            select(EmailCampaignEnrollment).where(
                EmailCampaignEnrollment.id.in_(enrollment_ids)
            )
        )
        for e in er.scalars().all():
            enroll_map[e.id] = e
        lead_ids = [e.lead_id for e in enroll_map.values()]
        lr = await db.execute(select(Lead).where(Lead.id.in_(lead_ids)))
        for lead in lr.scalars().all():
            lead_map[lead.id] = lead

    for outbox in failed_list:
        kind = classify_message(
            outbox.error_message,
            auto_re=auto_re,
            bounce_re=bounce_re,
            bl_email=bl_email,
            bl_domain=bl_domain,
        )
        if not kind:
            continue
        enrollment = enroll_map.get(outbox.enrollment_id)
        lead = lead_map.get(outbox.lead_id) if outbox.lead_id else None
        if not enrollment or not lead:
            continue
        note = outbox.error_message[:500] if outbox.error_message else None
        if kind in ("blacklist_email", "blacklist_domain"):
            await blacklist_enrollment(
                db,
                enrollment,
                lead,
                reason=SuppressionReason.MANUAL,
                campaign_id=campaign.id,
                tenant_id=tenant_id,
                note=note or f"Regel: {kind}",
            )
            auto_n += 1
            continue
        if kind == "auto_reply":
            if not enrollment.auto_reply_at:
                enrollment.auto_reply_at = datetime.utcnow()
                auto_n += 1
            if ws.auto_blacklist_on_auto_reply:
                await blacklist_enrollment(
                    db,
                    enrollment,
                    lead,
                    reason=SuppressionReason.AUTO_REPLY,
                    campaign_id=campaign.id,
                    tenant_id=tenant_id,
                    note=note,
                )
        elif kind == "bounce":
            enrollment.status = EnrollmentStatus.BOUNCED
            bounce_n += 1
            if ws.auto_blacklist_on_bounce:
                await blacklist_enrollment(
                    db,
                    enrollment,
                    lead,
                    reason=SuppressionReason.BOUNCE,
                    campaign_id=campaign.id,
                    tenant_id=tenant_id,
                    note=note,
                )

    enrollments = await db.execute(
        select(EmailCampaignEnrollment, Lead)
        .join(Lead, Lead.id == EmailCampaignEnrollment.lead_id)
        .where(
            EmailCampaignEnrollment.campaign_id == campaign.id,
            EmailCampaignEnrollment.tenant_id == tenant_id,
        )
    )
    for enrollment, lead in enrollments.all():
        if lead.status == LeadStatus.DO_NOT_CONTACT and not enrollment.blacklisted_at:
            dnc_n += 1
            await blacklist_enrollment(
                db,
                enrollment,
                lead,
                reason=SuppressionReason.MANUAL,
                campaign_id=campaign.id,
                tenant_id=tenant_id,
                note="Lead-Status: Kein Kontakt",
            )

    sent_counts: dict[int, int] = {}
    sc = await db.execute(
        select(EmailOutbox.enrollment_id, func.count(EmailOutbox.id))
        .where(
            EmailOutbox.campaign_id == campaign.id,
            EmailOutbox.status == OutboxStatus.SENT,
        )
        .group_by(EmailOutbox.enrollment_id)
    )
    for eid, cnt in sc.all():
        sent_counts[eid] = int(cnt)

    scores_updated = 0
    er2 = await db.execute(
        select(EmailCampaignEnrollment).where(
            EmailCampaignEnrollment.campaign_id == campaign.id,
            EmailCampaignEnrollment.tenant_id == tenant_id,
        )
    )
    for enrollment in er2.scalars().all():
        new_score = compute_open_score(
            enrollment,
            sent_counts.get(enrollment.id, 0),
            total_steps,
        )
        if enrollment.open_score != new_score:
            enrollment.open_score = new_score
            scores_updated += 1

    await db.commit()
    return {
        "auto_reply_detected": auto_n,
        "bounce_detected": bounce_n,
        "do_not_contact": dnc_n,
        "scores_updated": scores_updated,
    }


async def _outbox_rows(
    db: AsyncSession,
    campaign_id: int,
    statuses: List[OutboxStatus],
    limit: int = 80,
) -> List[dict]:
    step_orders = {
        s.id: s.step_order
        for s in (
            await db.execute(
                select(EmailCampaignStep).where(EmailCampaignStep.campaign_id == campaign_id)
            )
        ).scalars().all()
    }
    result = await db.execute(
        select(EmailOutbox, Lead)
        .join(Lead, Lead.id == EmailOutbox.lead_id)
        .where(
            EmailOutbox.campaign_id == campaign_id,
            EmailOutbox.status.in_(statuses),
        )
        .order_by(EmailOutbox.scheduled_at.desc())
        .limit(limit)
    )
    rows = []
    for outbox, lead in result.all():
        rows.append(
            {
                "id": outbox.id,
                "lead_id": lead.id,
                "company_name": lead.company_name or "—",
                "to_email": outbox.to_email,
                "subject": outbox.subject,
                "step_order": step_orders.get(outbox.step_id, 0),
                "status": outbox.status.value,
                "scheduled_at": outbox.scheduled_at,
                "sent_at": outbox.sent_at,
                "error_message": outbox.error_message,
            }
        )
    return rows


async def get_campaign_performance(
    db: AsyncSession,
    campaign_id: int,
    tenant_id: uuid.UUID,
    *,
    run_scan: bool = True,
) -> Optional[dict]:
    campaign = await load_campaign(db, campaign_id, tenant_id)
    if not campaign:
        return None

    if run_scan:
        await scan_campaign_signals(db, campaign, tenant_id)
        campaign = await load_campaign(db, campaign_id, tenant_id)

    stats = await get_campaign_stats(db, campaign_id, tenant_id)
    sending = (
        await db.execute(
            select(func.count(EmailOutbox.id)).where(
                EmailOutbox.campaign_id == campaign_id,
                EmailOutbox.status == OutboxStatus.SENDING,
            )
        )
    ).scalar() or 0
    cancelled = (
        await db.execute(
            select(func.count(EmailOutbox.id)).where(
                EmailOutbox.campaign_id == campaign_id,
                EmailOutbox.status == OutboxStatus.CANCELLED,
            )
        )
    ).scalar() or 0
    avg_score = (
        await db.execute(
            select(func.avg(EmailCampaignEnrollment.open_score)).where(
                EmailCampaignEnrollment.campaign_id == campaign_id,
                EmailCampaignEnrollment.tenant_id == tenant_id,
            )
        )
    ).scalar()
    auto_reply_count = (
        await db.execute(
            select(func.count(EmailCampaignEnrollment.id)).where(
                EmailCampaignEnrollment.campaign_id == campaign_id,
                EmailCampaignEnrollment.auto_reply_at.isnot(None),
            )
        )
    ).scalar() or 0
    blacklist_count = (
        await db.execute(
            select(func.count(EmailSuppression.id)).where(
                EmailSuppression.tenant_id == tenant_id,
                or_(
                    EmailSuppression.campaign_id == campaign_id,
                    EmailSuppression.lead_id.in_(
                        select(EmailCampaignEnrollment.lead_id).where(
                            EmailCampaignEnrollment.campaign_id == campaign_id
                        )
                    ),
                ),
            )
        )
    ).scalar() or 0
    completed = (
        await db.execute(
            select(func.count(EmailCampaignEnrollment.id)).where(
                EmailCampaignEnrollment.campaign_id == campaign_id,
                EmailCampaignEnrollment.status == EnrollmentStatus.COMPLETED,
            )
        )
    ).scalar() or 0
    active_enrollments = (
        await db.execute(
            select(func.count(EmailCampaignEnrollment.id)).where(
                EmailCampaignEnrollment.campaign_id == campaign_id,
                EmailCampaignEnrollment.status == EnrollmentStatus.ACTIVE,
            )
        )
    ).scalar() or 0

    sent = await _outbox_rows(db, campaign_id, [OutboxStatus.SENT])
    planned = await _outbox_rows(
        db,
        campaign_id,
        [OutboxStatus.PENDING, OutboxStatus.SENDING],
    )

    enroll_rows = await db.execute(
        select(EmailCampaignEnrollment, Lead)
        .join(Lead, Lead.id == EmailCampaignEnrollment.lead_id)
        .where(
            EmailCampaignEnrollment.campaign_id == campaign_id,
            EmailCampaignEnrollment.tenant_id == tenant_id,
            EmailCampaignEnrollment.auto_reply_at.isnot(None),
        )
        .order_by(EmailCampaignEnrollment.auto_reply_at.desc())
        .limit(50)
    )
    auto_replies = []
    for enrollment, lead in enroll_rows.all():
        auto_replies.append(
            {
                "enrollment_id": enrollment.id,
                "lead_id": lead.id,
                "company_name": lead.company_name or "—",
                "email": _recipient_email(lead) or "—",
                "open_score": enrollment.open_score,
                "status": enrollment.status.value,
                "auto_reply_at": enrollment.auto_reply_at,
                "blacklisted_at": enrollment.blacklisted_at,
                "reason": "auto_reply",
            }
        )

    sup_result = await db.execute(
        select(EmailSuppression, Lead)
        .outerjoin(Lead, Lead.id == EmailSuppression.lead_id)
        .where(
            EmailSuppression.tenant_id == tenant_id,
            or_(
                EmailSuppression.campaign_id == campaign_id,
                EmailSuppression.lead_id.in_(
                    select(EmailCampaignEnrollment.lead_id).where(
                        EmailCampaignEnrollment.campaign_id == campaign_id
                    )
                ),
            ),
        )
        .order_by(EmailSuppression.detected_at.desc())
        .limit(80)
    )
    blacklist = []
    for sup, lead in sup_result.all():
        blacklist.append(
            {
                "id": sup.id,
                "email": sup.email,
                "lead_id": sup.lead_id,
                "company_name": lead.company_name if lead else None,
                "reason": sup.reason.value,
                "note": sup.note,
                "detected_at": sup.detected_at,
            }
        )

    top_enrollments = await db.execute(
        select(EmailCampaignEnrollment, Lead)
        .join(Lead, Lead.id == EmailCampaignEnrollment.lead_id)
        .where(
            EmailCampaignEnrollment.campaign_id == campaign_id,
            EmailCampaignEnrollment.tenant_id == tenant_id,
        )
        .order_by(EmailCampaignEnrollment.open_score.desc())
        .limit(20)
    )
    enrollments_sample = []
    for enrollment, lead in top_enrollments.all():
        enrollments_sample.append(
            {
                "enrollment_id": enrollment.id,
                "lead_id": lead.id,
                "company_name": lead.company_name or "—",
                "email": _recipient_email(lead) or "—",
                "open_score": enrollment.open_score,
                "status": enrollment.status.value,
                "auto_reply_at": enrollment.auto_reply_at,
                "blacklisted_at": enrollment.blacklisted_at,
            }
        )

    return {
        "campaign_id": campaign.id,
        "campaign_name": campaign.name,
        "status": campaign.status.value,
        "summary": {
            **stats,
            "sending": sending,
            "cancelled": cancelled,
            "avg_open_score": round(float(avg_score or 0), 1),
            "auto_reply_count": auto_reply_count,
            "blacklist_count": blacklist_count,
            "completed": completed,
            "active_enrollments": active_enrollments,
        },
        "sent": sent,
        "planned": planned,
        "auto_replies": auto_replies,
        "blacklist": blacklist,
        "enrollments_sample": enrollments_sample,
    }


async def manual_blacklist_lead(
    db: AsyncSession,
    campaign_id: int,
    tenant_id: uuid.UUID,
    lead_id: int,
    note: Optional[str] = None,
) -> bool:
    campaign = await load_campaign(db, campaign_id, tenant_id)
    if not campaign:
        return False
    enrollment_r = await db.execute(
        select(EmailCampaignEnrollment).where(
            EmailCampaignEnrollment.campaign_id == campaign_id,
            EmailCampaignEnrollment.lead_id == lead_id,
        )
    )
    enrollment = enrollment_r.scalar_one_or_none()
    lead = await db.get(Lead, lead_id)
    if not lead or lead.tenant_id != tenant_id:
        return False
    if enrollment:
        await blacklist_enrollment(
            db,
            enrollment,
            lead,
            reason=SuppressionReason.MANUAL,
            campaign_id=campaign_id,
            tenant_id=tenant_id,
            note=note or "Manuell gesperrt",
        )
    else:
        email = _recipient_email(lead)
        if email:
            await upsert_suppression(
                db,
                tenant_id=tenant_id,
                email=email,
                reason=SuppressionReason.MANUAL,
                lead_id=lead_id,
                campaign_id=campaign_id,
                note=note,
            )
    await db.commit()
    return True
