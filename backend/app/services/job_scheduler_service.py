"""Geplante Discover-/Scrape-Jobs starten."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job import JobStatus, ScrapeJob
from app.services.job_runner import run_job

log = logging.getLogger("leadfactory.job_scheduler")


async def process_scheduled_jobs(db: AsyncSession) -> int:
    """Geplante und hängende PENDING-Jobs starten."""
    from app.services.job_recovery import reconcile_pending_jobs

    now = datetime.utcnow()
    result = await db.execute(
        select(ScrapeJob)
        .where(
            ScrapeJob.status == JobStatus.PENDING,
            ScrapeJob.scheduled_start_at.isnot(None),
            ScrapeJob.scheduled_start_at <= now,
        )
        .limit(10)
    )
    jobs = list(result.scalars().all())
    started = 0
    for job in jobs:
        job.scheduled_start_at = None
        await db.commit()
        asyncio.create_task(run_job(job.id))
        started += 1
        log.info("Scheduled job %s started", job.id)
    started += await reconcile_pending_jobs(db)
    return started
