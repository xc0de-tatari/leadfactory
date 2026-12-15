"""Kampagnen: Enrollment, Outbox-Planung, Aktivierung."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.email_campaign import CampaignStatus, EmailCampaign, EmailCampaignStep, EmailSender
from app.models.email_queue import (
    EmailCampaignEnrollment,
    EmailOutbox,
    EnrollmentStatus,
    OutboxStatus,
)
from app.models.email_suppression import EmailSuppression
from app.models.lead import Lead, LeadStatus
from app.schemas.lead import LeadFilter
from app.services.email_merge import merge_email_parts
from app.services.email_eligibility_service import marketing_permission_error, recipient_send_error
from app.services.lead_service import get_filtered_leads


def _recipient_email(lead: Lead) -> Optional[str]:
    return lead.contact_email or lead.email


def utc_naive(value: datetime) -> datetime:
    """Database timestamps are UTC without tzinfo; ISO offsets preserve instants."""
    return value.astimezone(timezone.utc).replace(tzinfo=None) if value.tzinfo else value


async def complete_expired_campaign(db: AsyncSession, campaign: EmailCampaign, *, now=None) -> bool:
    now = utc_naive(now or datetime.utcnow())
    if not campaign.scheduled_end_at or utc_naive(campaign.scheduled_end_at) > now:
        return False
    campaign.status = CampaignStatus.COMPLETED
    await db.execute(update(EmailOutbox).where(
        EmailOutbox.campaign_id == campaign.id, EmailOutbox.tenant_id == campaign.tenant_id,
        EmailOutbox.status == OutboxStatus.PENDING,
    ).values(status=OutboxStatus.CANCELLED, error_message="Kampagnen-Endzeit erreicht"))
    await db.execute(update(EmailCampaignEnrollment).where(
        EmailCampaignEnrollment.campaign_id == campaign.id,
        EmailCampaignEnrollment.tenant_id == campaign.tenant_id,
        EmailCampaignEnrollment.status == EnrollmentStatus.ACTIVE,
    ).values(status=EnrollmentStatus.COMPLETED, next_send_at=None))
    await db.commit()
    return True


async def enroll_campaign_leads(
    db: AsyncSession,
    campaign: EmailCampaign,
    tenant_id: uuid.UUID,
    *,
    limit: int = 50_000,
    first_send_at: Optional[datetime] = None,
) -> dict:
    """Leads aus campaign.lead_filter einschreiben."""
    raw = dict(campaign.lead_filter or {})
    if isinstance(raw.get("city"), str) and raw["city"].strip():
        raw["city"] = [raw["city"].strip()]
    audience_mode = raw.get("audience_mode", "filter")
    if audience_mode == "selected":
        lead_ids = raw.get("lead_ids") or []
        if not lead_ids:
            return {"enrolled": 0, "skipped": 0, "matched": 0}
        filters = LeadFilter(
            lead_ids=lead_ids,
            has_email=True,
            page=1,
            page_size=max(len(lead_ids), 1),
        )
    else:
        filters = LeadFilter(**{**raw, "page": 1, "page_size": limit})
    leads, total = await get_filtered_leads(db, filters, tenant_id)

    from app.services.outreach_rules_service import (
        email_matches_blacklist_rules,
        get_classifiers_for_tenant,
    )

    suppressed: set[str] = set()
    sup_rows = await db.execute(
        select(EmailSuppression.email).where(EmailSuppression.tenant_id == tenant_id)
    )
    suppressed = {e.lower() for e in sup_rows.scalars().all() if e}
    _, _, bl_email, bl_domain = await get_classifiers_for_tenant(db, tenant_id)

    candidate_ids: List[int] = []
    enrolled = 0
    skipped = 0
    for lead in leads:
        if lead.status in (
            LeadStatus.DO_NOT_CONTACT,
            LeadStatus.WAITING,
            LeadStatus.REJECTED,
            LeadStatus.CONVERTED,
        ):
            skipped += 1
            continue
        email = _recipient_email(lead)
        if marketing_permission_error(lead, tenant_id, email):
            skipped += 1
            continue
        if email.lower() in suppressed:
            skipped += 1
            continue
        if email_matches_blacklist_rules(
            email, bl_email=bl_email, bl_domain=bl_domain
        ):
            skipped += 1
            continue
        candidate_ids.append(lead.id)

    already_enrolled: set[int] = set()
    if candidate_ids:
        existing = await db.execute(
            select(EmailCampaignEnrollment.lead_id).where(
                EmailCampaignEnrollment.campaign_id == campaign.id,
                EmailCampaignEnrollment.lead_id.in_(candidate_ids),
            )
        )
        already_enrolled = set(existing.scalars().all())

    for lead in leads:
        if lead.id not in candidate_ids:
            continue
        if lead.id in already_enrolled:
            skipped += 1
            continue
        next_at = first_send_at or datetime.utcnow()
        db.add(
            EmailCampaignEnrollment(
                tenant_id=tenant_id,
                campaign_id=campaign.id,
                lead_id=lead.id,
                status=EnrollmentStatus.ACTIVE,
                current_step_order=1,
                next_send_at=next_at,
            )
        )
        enrolled += 1

    await db.commit()
    return {"enrolled": enrolled, "skipped": skipped, "matched": total}


async def schedule_pending_steps(
    db: AsyncSession,
    campaign: EmailCampaign,
    tenant_id: uuid.UUID,
) -> int:
    """Erzeugt Outbox-Einträge für fällige Enrollments ohne offenes Pending."""
    if await complete_expired_campaign(db, campaign):
        return 0
    steps = sorted(campaign.steps or [], key=lambda s: s.step_order)
    if not steps:
        return 0

    result = await db.execute(
        select(EmailCampaignEnrollment)
        .where(
            EmailCampaignEnrollment.campaign_id == campaign.id,
            EmailCampaignEnrollment.tenant_id == tenant_id,
            EmailCampaignEnrollment.status == EnrollmentStatus.ACTIVE,
            EmailCampaignEnrollment.next_send_at <= datetime.utcnow(),
        )
        .limit(500)
    )
    enrollments = result.scalars().all()
    if not enrollments:
        return 0

    enr_ids = [e.id for e in enrollments]
    pending_rows = await db.execute(
        select(EmailOutbox.enrollment_id).where(
            EmailOutbox.enrollment_id.in_(enr_ids),
            EmailOutbox.status.in_([OutboxStatus.PENDING, OutboxStatus.SENDING]),
        )
    )
    pending_enrollment_ids = set(pending_rows.scalars().all())

    lead_ids = list({e.lead_id for e in enrollments})
    leads_result = await db.execute(select(Lead).where(Lead.id.in_(lead_ids)))
    leads_by_id = {l.id: l for l in leads_result.scalars().all()}

    sender_id = await _pick_sender_id(db, campaign, tenant_id)
    sender = await db.get(EmailSender, sender_id) if sender_id else None
    scheduled = 0

    for enr in enrollments:
        if enr.id in pending_enrollment_ids:
            continue

        step = next((s for s in steps if s.step_order == enr.current_step_order), None)
        if not step:
            enr.status = EnrollmentStatus.COMPLETED
            enr.next_send_at = None
            continue

        lead = leads_by_id.get(enr.lead_id)
        if not lead or lead.tenant_id != tenant_id:
            enr.status = EnrollmentStatus.SKIPPED
            continue
        if lead.status in (
            LeadStatus.WAITING,
            LeadStatus.DO_NOT_CONTACT,
            LeadStatus.REJECTED,
            LeadStatus.CONVERTED,
        ):
            enr.status = EnrollmentStatus.PAUSED
            enr.next_send_at = None
            continue
        if enr.replied_at:
            enr.status = EnrollmentStatus.PAUSED
            enr.next_send_at = None
            continue

        to = _recipient_email(lead)
        if await recipient_send_error(db, lead, tenant_id, to):
            enr.status = EnrollmentStatus.SKIPPED
            continue

        subj, html, text, ctx, sal = merge_email_parts(
            step.subject, step.body_html, step.body_text, lead, sender=sender
        )

        db.add(
            EmailOutbox(
                tenant_id=tenant_id,
                campaign_id=campaign.id,
                enrollment_id=enr.id,
                lead_id=lead.id,
                step_id=step.id,
                sender_id=sender_id,
                to_email=to,
                subject=subj,
                body_html=html,
                body_text=text,
                merge_snapshot={**ctx, "anrede_reason": sal.reason},
                status=OutboxStatus.PENDING,
                scheduled_at=max(
                    datetime.utcnow(),
                    enr.next_send_at or datetime.utcnow(),
                ),
            )
        )
        scheduled += 1

    await db.commit()
    return scheduled


async def _pick_sender_id(
    db: AsyncSession, campaign: EmailCampaign, tenant_id: uuid.UUID
) -> Optional[int]:
    from app.models.email_campaign import EmailSender

    ids = campaign.sender_ids or []
    q = select(EmailSender).where(
        EmailSender.tenant_id == tenant_id,
        EmailSender.is_active.is_(True),
    )
    if ids:
        q = q.where(EmailSender.id.in_(ids))
    result = await db.execute(q.order_by(EmailSender.id.asc()))
    senders = result.scalars().all()
    if not senders:
        return None
    today = datetime.utcnow().strftime("%Y-%m-%d")
    from app.models.email_queue import EmailSenderDailyUsage

    sender_ids = [s.id for s in senders]
    usage_rows = await db.execute(
        select(
            EmailSenderDailyUsage.sender_id,
            EmailSenderDailyUsage.sent_count,
        ).where(
            EmailSenderDailyUsage.sender_id.in_(sender_ids),
            EmailSenderDailyUsage.usage_date == today,
        )
    )
    usage_map = {row[0]: row[1] for row in usage_rows.all()}

    best = None
    best_count = 10**9
    for s in senders:
        count = usage_map.get(s.id, 0)
        if count < s.daily_limit and count < best_count:
            best = s.id
            best_count = count
    return best or (senders[0].id if senders else None)


def in_send_window(campaign: EmailCampaign, now: datetime) -> bool:
    if not campaign.send_window_start or not campaign.send_window_end:
        return True
    try:
        tz = ZoneInfo(campaign.timezone or "Europe/Berlin")
    except Exception:
        tz = ZoneInfo("Europe/Berlin")
    local = now.replace(tzinfo=ZoneInfo("UTC")).astimezone(tz).time()
    return campaign.send_window_start <= local <= campaign.send_window_end


async def advance_enrollment_after_send(
    db: AsyncSession,
    enrollment: EmailCampaignEnrollment,
    campaign: EmailCampaign,
    step_order: int,
) -> None:
    steps = sorted(campaign.steps or [], key=lambda s: s.step_order)
    next_order = step_order + 1
    next_step = next((s for s in steps if s.step_order == next_order), None)
    enrollment.last_sent_at = datetime.utcnow()
    if not next_step:
        enrollment.status = EnrollmentStatus.COMPLETED
        enrollment.next_send_at = None
        return
    enrollment.current_step_order = next_order
    enrollment.next_send_at = datetime.utcnow() + timedelta(days=next_step.delay_days)


async def cancel_campaign_pending(
    db: AsyncSession, campaign_id: int, tenant_id: uuid.UUID
) -> dict:
    """Pausiert Kampagne und bricht alle wartenden Sends ab."""
    campaign = await load_campaign(db, campaign_id, tenant_id)
    if not campaign:
        return {"cancelled": 0, "status": "paused"}

    campaign.status = CampaignStatus.PAUSED

    pending_count = (
        await db.execute(
            select(func.count(EmailOutbox.id)).where(
                EmailOutbox.campaign_id == campaign_id,
                EmailOutbox.tenant_id == tenant_id,
                EmailOutbox.status.in_([OutboxStatus.PENDING, OutboxStatus.SENDING]),
            )
        )
    ).scalar() or 0

    await db.execute(
        update(EmailOutbox)
        .where(
            EmailOutbox.campaign_id == campaign_id,
            EmailOutbox.tenant_id == tenant_id,
            EmailOutbox.status.in_([OutboxStatus.PENDING, OutboxStatus.SENDING]),
        )
        .values(status=OutboxStatus.CANCELLED)
    )
    await db.execute(
        update(EmailCampaignEnrollment)
        .where(
            EmailCampaignEnrollment.campaign_id == campaign_id,
            EmailCampaignEnrollment.tenant_id == tenant_id,
            EmailCampaignEnrollment.status == EnrollmentStatus.ACTIVE,
        )
        .values(
            status=EnrollmentStatus.PAUSED,
            next_send_at=None,
        )
    )
    await db.commit()
    return {"cancelled": int(pending_count), "status": "paused"}


async def send_campaign_test_email(
    db: AsyncSession,
    campaign_id: int,
    tenant_id: uuid.UUID,
    lead_id: int,
    *,
    step_order: int = 1,
) -> dict:
    """Eine Test-Mail an genau einen Lead — ohne Massen-Enrollment."""
    from app.services.email_transport import send_email

    campaign = await load_campaign(db, campaign_id, tenant_id)
    if not campaign or not campaign.steps:
        raise ValueError("Kampagne oder Sequenz fehlt")
    step = next((s for s in campaign.steps if s.step_order == step_order), None)
    if not step:
        raise ValueError("Sequenz-Schritt nicht gefunden")

    lead_r = await db.execute(
        select(Lead).where(Lead.id == lead_id, Lead.tenant_id == tenant_id)
    )
    lead = lead_r.scalar_one_or_none()
    if not lead:
        raise ValueError("Lead nicht gefunden")
    to = _recipient_email(lead)
    if not to:
        raise ValueError("Lead hat keine E-Mail-Adresse")

    error = await recipient_send_error(db, lead, tenant_id, to)
    if error:
        raise ValueError(error)

    sender_id = await _pick_sender_id(db, campaign, tenant_id)
    if not sender_id:
        raise ValueError("Kein aktiver Absender")

    sender = await db.get(EmailSender, sender_id)
    if not sender:
        raise ValueError("Absender nicht gefunden")
    from app.services.email_sender_service import sender_send_error
    sender_error = await sender_send_error(db, sender, tenant_id)
    if sender_error:
        raise ValueError(sender_error)

    from app.services.billing_service import assert_mail_send_allowed, record_mail_sent
    from app.services.email_dispatcher import _sender_has_capacity, _increment_sender_usage, _campaign_under_daily_cap

    if not await _sender_has_capacity(db, sender) or not await _campaign_under_daily_cap(db, campaign):
        raise ValueError("Tageslimit für Absender oder Kampagne erreicht")
    await assert_mail_send_allowed(db, tenant_id, 1)

    subj, html, text, _, _ = merge_email_parts(
        step.subject, step.body_html, step.body_text, lead, sender=sender
    )
    from app.core.config import settings
    if settings.email_dispatch_mode.lower() != "dry_run":
        from app.services.email_permission_service import with_unsubscribe_footer
        html, text = with_unsubscribe_footer(tenant_id, lead.id, to, html, text)
    ok, err = await send_email(
        to_email=to,
        from_email=sender.from_email,
        from_name=sender.from_name or "",
        subject=subj,
        body_html=html,
        body_text=text,
    )
    if not ok:
        raise ValueError(err or "Versand fehlgeschlagen")
    from app.core.config import settings
    if settings.email_dispatch_mode.lower() != "dry_run":
        await _increment_sender_usage(db, sender.id)
        await record_mail_sent(db, tenant_id, 1)
        await db.commit()

    return {
        "to_email": to,
        "subject": subj,
        "dispatch_mode": settings.email_dispatch_mode,
    }


async def get_campaign_stats(
    db: AsyncSession, campaign_id: int, tenant_id: uuid.UUID
) -> dict:
    enrolled = (
        await db.execute(
            select(func.count(EmailCampaignEnrollment.id)).where(
                EmailCampaignEnrollment.campaign_id == campaign_id,
                EmailCampaignEnrollment.tenant_id == tenant_id,
            )
        )
    ).scalar() or 0

    sent = (
        await db.execute(
            select(func.count(EmailOutbox.id)).where(
                EmailOutbox.campaign_id == campaign_id,
                EmailOutbox.status == OutboxStatus.SENT,
            )
        )
    ).scalar() or 0

    pending = (
        await db.execute(
            select(func.count(EmailOutbox.id)).where(
                EmailOutbox.campaign_id == campaign_id,
                EmailOutbox.status == OutboxStatus.PENDING,
            )
        )
    ).scalar() or 0

    failed = (
        await db.execute(
            select(func.count(EmailOutbox.id)).where(
                EmailOutbox.campaign_id == campaign_id,
                EmailOutbox.status == OutboxStatus.FAILED,
            )
        )
    ).scalar() or 0

    sending = (
        await db.execute(
            select(func.count(EmailOutbox.id)).where(
                EmailOutbox.campaign_id == campaign_id,
                EmailOutbox.status == OutboxStatus.SENDING,
            )
        )
    ).scalar() or 0

    avg_open = (
        await db.execute(
            select(func.avg(EmailCampaignEnrollment.open_score)).where(
                EmailCampaignEnrollment.campaign_id == campaign_id,
                EmailCampaignEnrollment.tenant_id == tenant_id,
            )
        )
    ).scalar()

    return {
        "enrolled": enrolled,
        "sent": sent,
        "pending": pending,
        "failed": failed,
        "sending": sending,
        "avg_open_score": round(float(avg_open or 0), 1),
    }


async def load_campaign(db: AsyncSession, campaign_id: int, tenant_id: uuid.UUID) -> Optional[EmailCampaign]:
    result = await db.execute(
        select(EmailCampaign)
        .where(EmailCampaign.id == campaign_id, EmailCampaign.tenant_id == tenant_id)
        .options(selectinload(EmailCampaign.steps))
    )
    return result.scalar_one_or_none()
