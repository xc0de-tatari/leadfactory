"""Kampagne aktivieren / planen — Filter-Zielgruppe + Scheduler."""

from __future__ import annotations

import uuid
from datetime import datetime, time, timezone
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.models.email_campaign import CampaignStatus, EmailCampaign, EmailSender
from app.services.campaign_service import (
    enroll_campaign_leads,
    load_campaign,
    schedule_pending_steps,
    complete_expired_campaign,
    utc_naive,
)


async def default_sender_ids(db: AsyncSession, tenant_id: uuid.UUID) -> List[int]:
    result = await db.execute(
        select(EmailSender.id)
        .where(EmailSender.tenant_id == tenant_id, EmailSender.is_active.is_(True))
        .order_by(EmailSender.id.asc())
        .limit(5)
    )
    return list(result.scalars().all())


async def ensure_campaign_send_ready(
    db: AsyncSession,
    campaign: EmailCampaign,
    tenant_id: uuid.UUID,
    *,
    sender_ids: Optional[List[int]] = None,
) -> None:
    if not campaign.steps:
        raise ValueError("Mindestens einen Sequenz-Schritt anlegen")
    ids = sender_ids if sender_ids is not None else (campaign.sender_ids or [])
    if not ids:
        ids = await default_sender_ids(db, tenant_id)
    if not ids:
        raise ValueError(
            "Kein Absender-Account — unter Outreach → Versand zuerst einen Sender anlegen"
        )
    campaign.sender_ids = ids
    if not campaign.send_window_start:
        campaign.send_window_start = time(9, 0)
    if not campaign.send_window_end:
        campaign.send_window_end = time(17, 0)


def _normalize_lead_filter(campaign: EmailCampaign) -> dict:
    raw = dict(campaign.lead_filter or {})
    if isinstance(raw.get("city"), str) and str(raw["city"]).strip():
        raw["city"] = [str(raw["city"]).strip()]
    if not raw.get("audience_mode"):
        if raw.get("lead_ids"):
            raw["audience_mode"] = "selected"
        else:
            raw["audience_mode"] = "filter"
    if raw.get("audience_mode") == "filter" and raw.get("has_email") is None:
        raw["has_email"] = True
    campaign.lead_filter = raw
    return raw


async def activate_campaign_full(
    db: AsyncSession,
    campaign_id: int,
    tenant_id: uuid.UUID,
    *,
    sender_ids: Optional[List[int]] = None,
    first_send_at: Optional[datetime] = None,
) -> dict:
    """Einschreiben (Filter oder Auswahl), Outbox planen, Status active."""
    campaign = await load_campaign(db, campaign_id, tenant_id)
    if not campaign:
        raise ValueError("Kampagne nicht gefunden")
    if await complete_expired_campaign(db, campaign):
        raise ValueError("Kampagnen-Endzeit ist bereits erreicht. Bitte Zeitraum neu planen.")
    first_send_at = utc_naive(first_send_at) if first_send_at else None
    if campaign.status == CampaignStatus.ACTIVE:
        scheduled = await schedule_pending_steps(db, campaign, tenant_id)
        return {
            "status": "active",
            "enroll": {"enrolled": 0, "skipped": 0, "matched": 0},
            "scheduled_outbox": scheduled,
            "dispatch_mode": settings.email_dispatch_mode,
            "message": "Kampagne läuft bereits — Outbox aktualisiert",
        }

    if campaign.status == CampaignStatus.SCHEDULED:
        await ensure_campaign_send_ready(db, campaign, tenant_id, sender_ids=sender_ids)
        campaign.status = CampaignStatus.ACTIVE
        scheduled = await schedule_pending_steps(db, campaign, tenant_id)
        await db.commit()
        return {
            "status": "active",
            "enroll": {"enrolled": 0, "skipped": 0, "matched": 0},
            "scheduled_outbox": scheduled,
            "dispatch_mode": settings.email_dispatch_mode,
            "message": "Geplante Kampagne gestartet — Versand läuft.",
        }

    await ensure_campaign_send_ready(db, campaign, tenant_id, sender_ids=sender_ids)
    _normalize_lead_filter(campaign)

    lf = campaign.lead_filter or {}
    mode = lf.get("audience_mode", "filter")
    if mode == "selected" and not (lf.get("lead_ids") or []):
        raise ValueError("Keine Empfänger ausgewählt — Zielgruppe festlegen")

    when = first_send_at or datetime.utcnow()
    enroll_result = await enroll_campaign_leads(
        db, campaign, tenant_id, first_send_at=when
    )
    campaign = await load_campaign(db, campaign_id, tenant_id)
    scheduled = await schedule_pending_steps(db, campaign, tenant_id)
    campaign.status = CampaignStatus.ACTIVE
    campaign.scheduled_start_at = campaign.scheduled_start_at or when
    await db.commit()

    return {
        "status": "active",
        "enroll": enroll_result,
        "scheduled_outbox": scheduled,
        "dispatch_mode": settings.email_dispatch_mode,
        "message": (
            f"Aktiv: {enroll_result.get('enrolled', 0)} Lead(s) eingeschrieben, "
            f"{scheduled} Send(s) in Warteschlange."
        ),
    }


async def schedule_campaign(
    db: AsyncSession,
    campaign_id: int,
    tenant_id: uuid.UUID,
    *,
    scheduled_start_at: datetime,
    scheduled_end_at: Optional[datetime] = None,
    auto_activate: bool = True,
    sender_ids: Optional[List[int]] = None,
    enroll_now: bool = True,
    max_per_day: Optional[int] = None,
) -> dict:
    scheduled_start_at = utc_naive(scheduled_start_at)
    scheduled_end_at = utc_naive(scheduled_end_at) if scheduled_end_at else None
    if scheduled_end_at and (scheduled_end_at <= scheduled_start_at or scheduled_end_at <= datetime.utcnow()):
        raise ValueError("Endzeit muss nach der Startzeit und in der Zukunft liegen")
    campaign = await load_campaign(db, campaign_id, tenant_id)
    if not campaign:
        raise ValueError("Kampagne nicht gefunden")

    await ensure_campaign_send_ready(db, campaign, tenant_id, sender_ids=sender_ids)
    _normalize_lead_filter(campaign)

    campaign.scheduled_start_at = scheduled_start_at
    campaign.scheduled_end_at = scheduled_end_at
    campaign.auto_activate = auto_activate
    if max_per_day is not None:
        from app.services.outreach_limits import clamp_campaign_max_per_day
        campaign.max_per_day = clamp_campaign_max_per_day(max_per_day)

    enrolled = 0
    if enroll_now and scheduled_start_at > datetime.utcnow():
        res = await enroll_campaign_leads(
            db,
            campaign,
            tenant_id,
            first_send_at=scheduled_start_at,
        )
        enrolled = int(res.get("enrolled") or 0)
        campaign.status = CampaignStatus.SCHEDULED
    elif auto_activate and scheduled_start_at <= datetime.utcnow():
        await db.flush()
        result = await activate_campaign_full(
            db,
            campaign_id,
            tenant_id,
            first_send_at=scheduled_start_at,
        )
        return {**result, "scheduled": False, "enrolled_preview": enrolled}
    else:
        campaign.status = CampaignStatus.SCHEDULED

    await db.commit()
    from app.services.schedule_parse import format_scheduled_de
    return {
        "status": campaign.status.value,
        "scheduled": True,
        "scheduled_start_at": scheduled_start_at.replace(tzinfo=timezone.utc).isoformat(),
        "enrolled_preview": enrolled,
        "message": (
            f"Geplant ab {format_scheduled_de(scheduled_start_at, timezone=campaign.timezone or 'Europe/Berlin')} — "
            f"{'automatischer Start' if auto_activate else 'manueller Start'}."
            + (f" {enrolled} Lead(s) vorgemerkt." if enrolled else "")
        ),
    }


async def get_campaign_calendar(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    *,
    from_date: datetime,
    to_date: datetime,
) -> dict:
    from app.services.campaign_service import get_campaign_stats

    from_date, to_date = utc_naive(from_date), utc_naive(to_date)

    result = await db.execute(
        select(EmailCampaign)
        .where(EmailCampaign.tenant_id == tenant_id)
        .order_by(
            EmailCampaign.scheduled_start_at.asc().nulls_last(),
            EmailCampaign.updated_at.desc(),
        )
    )
    items = []
    for c in result.scalars().all():
        anchor = c.scheduled_start_at or c.created_at
        if not anchor or anchor < from_date or anchor > to_date:
            continue
        stats = await get_campaign_stats(db, c.id, tenant_id)
        items.append(
            {
                "id": c.id,
                "name": c.name,
                "status": c.status.value,
                "scheduled_start_at": c.scheduled_start_at.replace(tzinfo=timezone.utc) if c.scheduled_start_at else None,
                "scheduled_end_at": c.scheduled_end_at.replace(tzinfo=timezone.utc) if c.scheduled_end_at else None,
                "timezone": c.timezone,
                "max_per_day": c.max_per_day,
                "enrolled": int(stats.get("enrolled") or 0),
                "pending_sends": int(stats.get("pending") or 0),
                "sent": int(stats.get("sent") or 0),
            }
        )
    return {"from_date": from_date, "to_date": to_date, "items": items}
