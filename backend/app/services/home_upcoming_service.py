"""Agenda auf Home: geplante Kampagnen & Discover-Jobs."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.email_campaign import CampaignStatus, EmailCampaign
from app.models.job import JobStatus, JobType, ScrapeJob


async def get_home_upcoming(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    *,
    days_ahead: int = 14,
) -> List[dict]:
    now = datetime.utcnow()
    end = now + timedelta(days=days_ahead)
    items: List[dict] = []

    camp = await db.execute(
        select(EmailCampaign)
        .where(
            EmailCampaign.tenant_id == tenant_id,
            EmailCampaign.scheduled_start_at.isnot(None),
            EmailCampaign.scheduled_start_at >= now - timedelta(hours=1),
            EmailCampaign.scheduled_start_at <= end,
            EmailCampaign.status.in_(
                [CampaignStatus.SCHEDULED, CampaignStatus.DRAFT, CampaignStatus.ACTIVE]
            ),
        )
        .order_by(EmailCampaign.scheduled_start_at.asc())
        .limit(15)
    )
    for c in camp.scalars().all():
        items.append(
            {
                "id": c.id,
                "kind": "campaign",
                "title": c.name,
                "scheduled_at": c.scheduled_start_at,
                "status": c.status.value,
            }
        )

    jobs = await db.execute(
        select(ScrapeJob)
        .where(
            ScrapeJob.tenant_id == tenant_id,
            ScrapeJob.scheduled_start_at.isnot(None),
            ScrapeJob.scheduled_start_at >= now - timedelta(hours=1),
            ScrapeJob.scheduled_start_at <= end,
            ScrapeJob.status == JobStatus.PENDING,
        )
        .order_by(ScrapeJob.scheduled_start_at.asc())
        .limit(10)
    )
    for j in jobs.scalars().all():
        label = "Discover"
        if j.job_type == JobType.GOOGLE_PLACES:
            q = (j.config or {}).get("query") or ""
            loc = (j.config or {}).get("location") or ""
            if q:
                label = f"Discover · {q}"
                if loc:
                    label += f" ({loc})"
        items.append(
            {
                "id": j.id,
                "kind": "job",
                "title": label,
                "scheduled_at": j.scheduled_start_at,
                "status": j.status.value,
            }
        )

    items.sort(key=lambda x: x["scheduled_at"] or now)
    return items[:20]
