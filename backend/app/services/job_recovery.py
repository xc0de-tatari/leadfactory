from __future__ import annotations

"""Erkennung und Bereinigung hängender / verwaister Scrape-Jobs."""

import asyncio
import logging
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.job import JobStatus, JobType, ScrapeJob

log = logging.getLogger("leadfactory.job_recovery")

INTERRUPTED_MESSAGE = (
    "Unterbrochen (Server-Neustart, Code-Reload oder Timeout). "
    "Bitte „Fortsetzen“ klicken – gespeicherte Suchseiten und Ergebnisse bleiben erhalten."
)

STALE_MESSAGE = (
    "Kein Fortschritt seit {minutes} Minuten – Job als unterbrochen markiert. "
    "Bitte „Fortsetzen“ nutzen."
)

PENDING_NEVER_STARTED_MESSAGE = (
    "Job wurde nicht gestartet (Server-Neustart oder Verbindungsabbruch). "
    "Bitte „Neu starten“ klicken."
)

PENDING_STUCK_MESSAGE = (
    "Start ausstehend seit über {minutes} Minuten — automatisch abgebrochen. "
    "Bitte „Neu starten“ nutzen."
)

# Sekunden bis ein PENDING-Job ohne laufenden Worker nachgezogen wird
PENDING_AUTO_DISPATCH_AFTER = 90
# Nach erneutem fehlgeschlagenem Start-Versuch endgültig als failed markieren
PENDING_FAIL_AFTER = 3600


def progress_heartbeat() -> str:
    return datetime.utcnow().isoformat()


def _stale_limit_seconds(job: ScrapeJob) -> int:
    """Lead-Import darf mehrere Minuten ohne sichtbaren Tick brauchen (Dedup-Cache, DB)."""
    if job.job_type == JobType.LEAD_IMPORT:
        return max(settings.job_stale_seconds, 900)
    return settings.job_stale_seconds


def is_job_stale(job: ScrapeJob, *, now: datetime | None = None) -> bool:
    if job.status != JobStatus.RUNNING:
        return False
    now = now or datetime.utcnow()
    limit = _stale_limit_seconds(job)
    config = job.config or {}
    last = config.get("last_progress_at")
    if last:
        try:
            last_dt = datetime.fromisoformat(str(last))
            return (now - last_dt) > timedelta(seconds=limit)
        except ValueError:
            pass
    if job.started_at:
        return (now - job.started_at) > timedelta(seconds=limit * 2)
    return (now - job.created_at) > timedelta(seconds=limit * 2)


async def mark_job_interrupted(
    session: AsyncSession,
    job: ScrapeJob,
    message: str,
    *, force: bool = False,
) -> bool:
    # Re-read after acquiring the lock: a monitor's identity-map snapshot must
    # never replace a newer paid-request reservation or page checkpoint.
    await session.refresh(job, with_for_update=True)
    if job.status not in (JobStatus.RUNNING, JobStatus.PENDING):
        return False
    if job.status == JobStatus.RUNNING and not force and not is_job_stale(job):
        return False
    job.status = JobStatus.FAILED
    job.error_message = message[:1000]
    job.completed_at = datetime.utcnow()
    config = dict(job.config or {})
    config["interrupted"] = True
    config['_worker_token'] = None
    job.config = config
    await session.commit()
    return True


async def reconcile_stale_jobs(session: AsyncSession, tenant_id=None) -> int:
    """Markiert hängende RUNNING-Jobs als failed (sichtbar in Pulse)."""
    query = select(ScrapeJob).where(ScrapeJob.status == JobStatus.RUNNING)
    if tenant_id is not None:
        query = query.where(ScrapeJob.tenant_id == tenant_id)
    result = await session.execute(query)
    jobs = result.scalars().all()
    now = datetime.utcnow()
    marked = 0
    for job in jobs:
        await session.refresh(job, with_for_update=True)
        if not is_job_stale(job, now=now):
            continue
        minutes = max(1, settings.job_stale_seconds // 60)
        if await mark_job_interrupted(session, job, STALE_MESSAGE.format(minutes=minutes)):
            marked += 1
    return marked


def _pending_age_seconds(job: ScrapeJob, *, now: datetime) -> float:
    anchor = job.scheduled_start_at or job.created_at
    if not anchor:
        return 0.0
    return max(0.0, (now - anchor).total_seconds())


def _should_dispatch_pending(job: ScrapeJob, *, now: datetime) -> bool:
    if job.status != JobStatus.PENDING:
        return False
    if job.scheduled_start_at and job.scheduled_start_at > now:
        return False
    return _pending_age_seconds(job, now=now) >= PENDING_AUTO_DISPATCH_AFTER


async def dispatch_pending_job(
    session: AsyncSession,
    job: ScrapeJob,
    *,
    force: bool = False,
) -> bool:
    """
    Startet einen PENDING-Job, der nie in run_job kam (Reload, Scheduler-Lücke).
    Gibt True zurück, wenn ein Worker angestoßen wurde.
    """
    from app.services.job_runner import run_job

    now = datetime.utcnow()
    if job.status != JobStatus.PENDING:
        return False
    if job.scheduled_start_at and job.scheduled_start_at > now:
        return False
    if not force and not _should_dispatch_pending(job, now=now):
        return False

    cfg = dict(job.config or {})
    if cfg.get("dispatch_attempted"):
        if _pending_age_seconds(job, now=now) >= PENDING_FAIL_AFTER:
            minutes = max(1, int(PENDING_FAIL_AFTER // 60))
            await mark_job_interrupted(session, job, PENDING_STUCK_MESSAGE.format(minutes=minutes))
            return False
        return False

    cfg["dispatch_attempted"] = progress_heartbeat()
    job.config = cfg
    if job.scheduled_start_at and job.scheduled_start_at <= now:
        job.scheduled_start_at = None
    await session.commit()

    asyncio.create_task(run_job(job.id))
    log.info("Dispatched orphaned pending job %s", job.id)
    return True


async def reconcile_pending_jobs(session: AsyncSession, tenant_id=None) -> int:
    """PENDING-Jobs nachstarten oder nach Timeout als failed markieren."""
    now = datetime.utcnow()
    query = select(ScrapeJob).where(ScrapeJob.status == JobStatus.PENDING)
    if tenant_id is not None:
        query = query.where(ScrapeJob.tenant_id == tenant_id)
    result = await session.execute(query)
    jobs = list(result.scalars().all())
    dispatched = 0
    failed = 0
    for job in jobs:
        cfg = job.config or {}
        if cfg.get("dispatch_attempted") and _pending_age_seconds(job, now=now) >= PENDING_FAIL_AFTER:
            minutes = max(1, int(PENDING_FAIL_AFTER // 60))
            await mark_job_interrupted(session, job, PENDING_STUCK_MESSAGE.format(minutes=minutes))
            failed += 1
            continue
        if await dispatch_pending_job(session, job):
            dispatched += 1
    return dispatched + failed


async def recover_orphaned_jobs_on_startup() -> int:
    """
    Nach Neustart: RUNNING als unterbrochen markieren.
    PENDING nicht sofort starten (Production/Render: verhindert OOM + langsamen Boot).
    """
    from app.core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as session:
        running = await session.execute(
            select(ScrapeJob).where(ScrapeJob.status == JobStatus.RUNNING)
        )
        jobs = list(running.scalars().all())
        for job in jobs:
            await mark_job_interrupted(session, job, INTERRUPTED_MESSAGE, force=True)

        touched = len(jobs)
        if (settings.deploy_env or "").strip().lower() != "production":
            pending = await session.execute(
                select(ScrapeJob).where(ScrapeJob.status == JobStatus.PENDING)
            )
            for job in pending.scalars().all():
                if await dispatch_pending_job(session, job, force=True):
                    touched += 1

        return touched
