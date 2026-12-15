"""Eingehende Kampagnen-Antwort → Sales Hub „Gewartet“ + Historie."""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Optional, Tuple

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.campaign_reply import CampaignLeadReply
from app.models.email_campaign import EmailCampaign
from app.models.email_queue import (
    EmailCampaignEnrollment,
    EmailOutbox,
    EnrollmentStatus,
    OutboxStatus,
)
from app.models.lead import Lead, LeadStatus
from app.models.sales_activity import ActivityType
from app.models.sales_notification import NotificationKind
from app.services.activity_service import log_activity
from app.services.campaign_performance_service import AUTO_REPLY_RE
from app.services.notification_service import notify_team
from app.services.resend_client import parse_from_header

_PREVIEW_LEN = 220


def _preview(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    t = re.sub(r"\s+", " ", text.strip())
    if len(t) <= _PREVIEW_LEN:
        return t
    return t[: _PREVIEW_LEN - 1] + "…"


def _is_auto_reply_text(subject: Optional[str], body: Optional[str]) -> bool:
    blob = f"{subject or ''}\n{body or ''}"
    return bool(AUTO_REPLY_RE.search(blob))


async def _find_lead_by_email(
    db: AsyncSession, tenant_id: uuid.UUID, email: str
) -> Optional[Lead]:
    norm = parse_from_header(email)
    if not norm:
        return None
    result = await db.execute(
        select(Lead).where(
            Lead.tenant_id == tenant_id,
            or_(
                Lead.email.ilike(norm),
                Lead.contact_email.ilike(norm),
            ),
        )
        .order_by(Lead.updated_at.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


async def _find_lead_by_email_any_tenant(
    db: AsyncSession, email: str
) -> Optional[Tuple[uuid.UUID, int]]:
    """Fallback: Lead mit aktivem Enrollment bevorzugen."""
    norm = parse_from_header(email)
    if not norm:
        return None
    result = await db.execute(
        select(Lead)
        .where(
            or_(
                Lead.email.ilike(norm),
                Lead.contact_email.ilike(norm),
            ),
        )
        .order_by(Lead.updated_at.desc())
        .limit(20)
    )
    leads = list(result.scalars().all())
    if not leads:
        return None
    lead_ids = [l.id for l in leads]
    enr = await db.execute(
        select(EmailCampaignEnrollment)
        .where(
            EmailCampaignEnrollment.lead_id.in_(lead_ids),
            EmailCampaignEnrollment.status.in_(
                [EnrollmentStatus.ACTIVE, EnrollmentStatus.PAUSED]
            ),
        )
        .order_by(EmailCampaignEnrollment.enrolled_at.desc())
        .limit(1)
    )
    active = enr.scalar_one_or_none()
    if active:
        lead = next((l for l in leads if l.id == active.lead_id), leads[0])
        return lead.tenant_id, lead.id
    return leads[0].tenant_id, leads[0].id


async def _latest_enrollment(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    lead_id: int,
    campaign_id: Optional[int],
) -> Optional[EmailCampaignEnrollment]:
    q = select(EmailCampaignEnrollment).where(
        EmailCampaignEnrollment.tenant_id == tenant_id,
        EmailCampaignEnrollment.lead_id == lead_id,
    )
    if campaign_id:
        q = q.where(EmailCampaignEnrollment.campaign_id == campaign_id)
    q = q.order_by(EmailCampaignEnrollment.enrolled_at.desc()).limit(1)
    result = await db.execute(q)
    return result.scalar_one_or_none()


async def _existing_reply(
    db: AsyncSession, tenant_id: uuid.UUID, source_key: Optional[str]
) -> Optional[CampaignLeadReply]:
    if not source_key:
        return None
    row = await db.execute(
        select(CampaignLeadReply).where(
            CampaignLeadReply.tenant_id == tenant_id,
            CampaignLeadReply.source_key == source_key,
        )
    )
    return row.scalar_one_or_none()


async def record_campaign_reply(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    from_email: str,
    subject: Optional[str] = None,
    body_text: Optional[str] = None,
    body_html: Optional[str] = None,
    lead_id: Optional[int] = None,
    campaign_id: Optional[int] = None,
    received_at: Optional[datetime] = None,
    source_key: Optional[str] = None,
    message_id: Optional[str] = None,
) -> dict:
    """Antwort speichern; echte Antworten → Lead „waiting“, Kampagne pausieren, kein weiterer Versand."""
    when = received_at or datetime.utcnow()

    existing = await _existing_reply(db, tenant_id, source_key)
    if existing:
        return {
            "ok": True,
            "lead_id": existing.lead_id,
            "reply_id": existing.id,
            "moved_to_waiting": False,
            "is_auto_reply": existing.is_auto_reply,
            "duplicate": True,
            "message": "Antwort bereits gespeichert (idempotent)",
        }

    auto = _is_auto_reply_text(subject, body_text or body_html)

    lead: Optional[Lead] = None
    if lead_id:
        lead = await db.get(Lead, lead_id)
        if lead and lead.tenant_id != tenant_id:
            lead = None
    if not lead:
        lead = await _find_lead_by_email(db, tenant_id, from_email)
    if not lead:
        raise ValueError("Kein Lead zu dieser Absender-Adresse gefunden")

    enrollment = await _latest_enrollment(db, tenant_id, lead.id, campaign_id)
    camp_id = campaign_id or (enrollment.campaign_id if enrollment else None)
    camp_name: Optional[str] = None
    if camp_id:
        camp = await db.get(EmailCampaign, camp_id)
        if camp and camp.tenant_id == tenant_id:
            camp_name = camp.name

    row = CampaignLeadReply(
        tenant_id=tenant_id,
        lead_id=lead.id,
        campaign_id=camp_id,
        enrollment_id=enrollment.id if enrollment else None,
        from_email=parse_from_header(from_email),
        subject=(subject or "").strip() or None,
        body_text=body_text,
        body_html=body_html,
        is_auto_reply=auto,
        source_key=source_key,
        message_id=message_id,
        received_at=when,
    )
    db.add(row)
    await db.flush()

    moved = False
    if not auto:
        if enrollment:
            enrollment.status = EnrollmentStatus.PAUSED
            enrollment.replied_at = enrollment.replied_at or when
            enrollment.next_send_at = None
            await db.execute(
                update(EmailOutbox)
                .where(
                    EmailOutbox.enrollment_id == enrollment.id,
                    EmailOutbox.status == OutboxStatus.PENDING,
                )
                .values(status=OutboxStatus.CANCELLED)
            )

        if lead.status not in (LeadStatus.CONVERTED, LeadStatus.REJECTED):
            old = lead.status.value
            if lead.status != LeadStatus.WAITING:
                lead.status = LeadStatus.WAITING
                lead.updated_at = datetime.utcnow()
                await log_activity(
                    db,
                    tenant_id,
                    lead.id,
                    ActivityType.STAGE_CHANGED,
                    "In Sales Hub: Gewartet",
                    body=f"Antwort auf Kampagne — vorher: {old}",
                    payload={
                        "from_status": old,
                        "to_status": "waiting",
                        "reply_id": row.id,
                    },
                    occurred_at=when,
                )
            moved = True

        preview = _preview(body_text or _strip_html(body_html))
        await log_activity(
            db,
            tenant_id,
            lead.id,
            ActivityType.EMAIL,
            f"Antwort: {subject or 'E-Mail'}",
            body=preview,
            payload={
                "direction": "inbound",
                "reply_id": row.id,
                "campaign_id": camp_id,
                "from_email": row.from_email,
            },
            occurred_at=when,
        )
        await notify_team(
            db,
            tenant_id,
            kind=NotificationKind.CAMPAIGN_REPLY,
            title=f"Antwort: {lead.company_name}",
            body=preview or subject or from_email,
            lead_id=lead.id,
            payload={"reply_id": row.id, "campaign_id": camp_id},
        )

    await db.commit()
    await db.refresh(row)

    return {
        "ok": True,
        "lead_id": lead.id,
        "reply_id": row.id,
        "moved_to_waiting": moved,
        "is_auto_reply": auto,
        "duplicate": False,
        "message": (
            "Auto-Antwort gespeichert (kein Wechsel nach Gewartet)"
            if auto
            else "Lead in Sales Hub → Gewartet — Versand gestoppt"
        ),
        "campaign_name": camp_name,
    }


def _strip_html(html: Optional[str]) -> Optional[str]:
    if not html:
        return None
    t = re.sub(r"<br\s*/?>", "\n", html, flags=re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t or None


async def list_lead_replies(
    db: AsyncSession, lead_id: int, tenant_id: uuid.UUID
) -> list[dict]:
    result = await db.execute(
        select(CampaignLeadReply, EmailCampaign.name)
        .outerjoin(EmailCampaign, CampaignLeadReply.campaign_id == EmailCampaign.id)
        .where(
            CampaignLeadReply.lead_id == lead_id,
            CampaignLeadReply.tenant_id == tenant_id,
        )
        .order_by(CampaignLeadReply.received_at.desc())
    )
    out: list[dict] = []
    for reply, camp_name in result.all():
        out.append(
            {
                "id": reply.id,
                "lead_id": reply.lead_id,
                "campaign_id": reply.campaign_id,
                "campaign_name": camp_name,
                "enrollment_id": reply.enrollment_id,
                "from_email": reply.from_email,
                "subject": reply.subject,
                "body_text": reply.body_text,
                "body_html": reply.body_html,
                "is_auto_reply": reply.is_auto_reply,
                "received_at": reply.received_at,
            }
        )
    return out


async def latest_reply_previews(
    db: AsyncSession, tenant_id: uuid.UUID, lead_ids: list[int]
) -> dict[int, dict]:
    if not lead_ids:
        return {}
    result = await db.execute(
        select(CampaignLeadReply)
        .where(
            CampaignLeadReply.tenant_id == tenant_id,
            CampaignLeadReply.lead_id.in_(lead_ids),
            CampaignLeadReply.is_auto_reply.is_(False),
        )
        .order_by(CampaignLeadReply.received_at.desc())
    )
    previews: dict[int, dict] = {}
    for row in result.scalars().all():
        if row.lead_id in previews:
            continue
        previews[row.lead_id] = {
            "last_reply_at": row.received_at,
            "last_reply_preview": _preview(row.body_text or _strip_html(row.body_html)),
            "last_reply_subject": row.subject,
        }
    return previews
