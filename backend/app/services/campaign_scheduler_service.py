"""Hintergrund: geplante Kampagnen zum Startdatum aktivieren."""

from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.email_campaign import CampaignStatus, EmailCampaign
from app.services.campaign_activation_service import activate_campaign_full

log = logging.getLogger("leadfactory.campaign_scheduler")


async def process_scheduled_campaigns(db: AsyncSession) -> int:
    """Aktiviert fällige SCHEDULED-Kampagnen (auto_activate=True)."""
    now = datetime.utcnow()
    result = await db.execute(
        select(EmailCampaign)
        .where(
            EmailCampaign.status == CampaignStatus.SCHEDULED,
            EmailCampaign.auto_activate.is_(True),
            EmailCampaign.scheduled_start_at.isnot(None),
            EmailCampaign.scheduled_start_at <= now,
        )
        .options(selectinload(EmailCampaign.steps))
        .limit(20)
    )
    campaigns = list(result.scalars().all())
    activated = 0
    for c in campaigns:
        if c.scheduled_end_at and c.scheduled_end_at < now:
            c.status = CampaignStatus.COMPLETED
            await db.commit()
            continue
        try:
            await activate_campaign_full(
                db,
                c.id,
                c.tenant_id,
                first_send_at=c.scheduled_start_at,
            )
            activated += 1
            log.info("Scheduled campaign %s activated", c.id)
        except Exception:
            log.exception("Failed to activate scheduled campaign %s", c.id)
    return activated
