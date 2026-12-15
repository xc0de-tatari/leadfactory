from __future__ import annotations

"""Background job runner for data collection tasks."""

import asyncio
import base64
from contextvars import ContextVar
from datetime import datetime
from io import StringIO
from typing import List, Optional
from urllib.parse import urlparse
from uuid import uuid4

import httpx
import pandas as pd
from sqlalchemy import cast, not_, or_, select, String, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.db_utils import lead_search_query_equals, tags_exclude_enrich_attempted
from app.models.job import JobStatus, JobType, ScrapeJob
from app.models.lead import DataSource, Lead
from app.scrapers.google_places import PlaceResult
from app.scrapers.impressum import ImpressumData, normalize_domain, scrape_impressum, scrape_website
from app.services.job_recovery import progress_heartbeat
from app.services.lead_dedup_service import find_existing_lead_id, normalize_email, register_batch_key
from app.services.lead_import_service import execute_import, parse_file_for_execute
from app.services.lead_import_staging import delete_staging_file, read_staging_file
from app.services.lead_service import calculate_lead_score


_worker_context: ContextVar[tuple[int, str] | None] = ContextVar('collection_worker', default=None)


def _assert_worker(job: ScrapeJob, worker_token: str | None = None) -> None:
    context = _worker_context.get()
    expected = worker_token or (context[1] if context and context[0] == job.id else None)
    if expected is not None and (job.status != JobStatus.RUNNING or (job.config or {}).get('_worker_token') != expected):
        from app.core.exceptions import AppError
        raise AppError('Dieser Suchlauf wurde unterbrochen.', code='discover_interrupted', status_code=409)


async def _require_active_worker(session: AsyncSession, *, lock: bool = True) -> None:
    context = _worker_context.get()
    if context:
        job = await session.get(ScrapeJob, context[0], populate_existing=True, with_for_update=lock)
        if job is None:
            from app.core.exceptions import AppError
            raise AppError('Der Suchlauf wurde entfernt.', code='discover_interrupted', status_code=409)
        _assert_worker(job)


async def _update_job_progress(job_id: int, increment: int = 1, *, worker_token: str | None = None) -> None:
    """Job-Fortschritt in eigener Session aktualisieren (thread-safe)."""
    async with AsyncSessionLocal() as session:
        job = await session.get(ScrapeJob, job_id, with_for_update=True)
        if job:
            _assert_worker(job, worker_token)
            job.progress += increment
            job.config = {
                **(job.config or {}),
                "last_progress_at": progress_heartbeat(),
            }
            await session.commit()


async def _update_job_config(job_id: int, extra: dict, *, worker_token: str | None = None) -> None:
    async with AsyncSessionLocal() as session:
        job = await session.get(ScrapeJob, job_id, with_for_update=True)
        if job:
            _assert_worker(job, worker_token)
            job.config = {
                **(job.config or {}),
                **extra,
                "last_progress_at": progress_heartbeat(),
            }
            await session.commit()


async def run_job(job_id: int) -> None:
    async with AsyncSessionLocal() as db:
        claim = await db.execute(
            update(ScrapeJob).where(ScrapeJob.id == job_id, ScrapeJob.status == JobStatus.PENDING)
            .values(status=JobStatus.RUNNING, started_at=datetime.utcnow())
            .execution_options(synchronize_session=False)
        )
        await db.commit()
        if claim.rowcount != 1:
            return
        job = await db.get(ScrapeJob, job_id, populate_existing=True)
        worker_token = uuid4().hex
        job.config = {**(job.config or {}), '_worker_token': worker_token, 'last_progress_at': progress_heartbeat()}
        await db.commit()

        count = 0
        worker_context = _worker_context.set((job_id, worker_token))
        try:
            if job.job_type == JobType.IMPRESSUM_SCAN:
                count = await _run_impressum_scan(job_id, job)
            elif job.job_type == JobType.GOOGLE_PLACES:
                count = await _run_google_places(job_id, job)
            elif job.job_type == JobType.BULK_ENRICH:
                count = await _run_bulk_enrich(job_id, job)
            elif job.job_type == JobType.CSV_IMPORT:
                count = await _run_csv_import(db, job)
            elif job.job_type == JobType.LEAD_IMPORT:
                count = await _run_lead_import(db, job)
            else:
                count = 0

            async with AsyncSessionLocal() as session:
                j = await session.get(ScrapeJob, job_id, with_for_update=True)
                if j and j.status == JobStatus.RUNNING and (j.config or {}).get('_worker_token') == worker_token:
                    j.status = JobStatus.COMPLETED
                    j.results_count = count
                    j.progress = j.total
                    j.completed_at = datetime.utcnow()
                    cfg = dict(j.config or {})
                    if j.job_type == JobType.GOOGLE_PLACES and "summary" not in cfg:
                        cfg["pipeline_phase"] = "done"
                        cfg["summary"] = _google_places_summary(cfg, count)
                        j.config = cfg
                    await session.commit()
        except Exception as exc:
            async with AsyncSessionLocal() as session:
                j = await session.get(ScrapeJob, job_id, with_for_update=True)
                if j and j.status == JobStatus.RUNNING and (j.config or {}).get('_worker_token') == worker_token:
                    from app.core.exceptions import AppError
                    j.status = JobStatus.FAILED
                    j.error_message = (exc.message if isinstance(exc, AppError) else "Der Suchlauf konnte nicht abgeschlossen werden. Bereits gespeicherte Ergebnisse bleiben erhalten. Bitte später fortsetzen.")[:1000]
                    j.completed_at = datetime.utcnow()
                    config = dict(j.config or {})
                    config['error_code'] = exc.code if isinstance(exc, AppError) else 'collection_failed'
                    j.config = config
                    j.results_count = max(count, int((config.get('discover') or {}).get('saved_new', 0)))
                    await session.commit()
            if job.job_type == JobType.GOOGLE_PLACES:
                from app.services.discover_service import refund_failed_discover
                await refund_failed_discover(job_id)
        finally:
            _worker_context.reset(worker_context)


async def _run_impressum_scan(job_id: int, job: ScrapeJob) -> int:
    config = job.config
    domains = config.get("domains", [])
    tags = config.get("tags", [])
    gdpr_basis = config.get("gdpr_legal_basis", "")

    async with AsyncSessionLocal() as session:
        j = await session.get(ScrapeJob, job_id)
        j.total = len(domains)
        await session.commit()

    saved: List[int] = []
    semaphore = asyncio.Semaphore(settings.max_concurrent_requests)

    async def process_domain(domain: str) -> None:
        async with semaphore:
            await asyncio.sleep(settings.request_delay_ms / 1000)
            async with httpx.AsyncClient(timeout=15.0) as client:
                data = await scrape_impressum(domain, client)

            if data.errors and not data.email:
                await _update_job_progress(job_id)
                return

            async with AsyncSessionLocal() as session:
                lead = Lead(
                    tenant_id=job.tenant_id,
                    company_name=data.company_name or normalize_domain(domain),
                    legal_form=data.legal_form,
                    email=data.email,
                    phone=data.phone,
                    website=build_website(domain),
                    street=data.street,
                    postal_code=data.postal_code,
                    city=data.city,
                    bundesland=data.bundesland,
                    handelsregister_number=data.handelsregister_number,
                    ust_id=data.ust_id,
                    geschaeftsfuehrer=data.geschaeftsfuehrer,
                    source=DataSource.IMPRESSUM,
                    source_url=data.impressum_url,
                    tags=tags,
                    gdpr_legal_basis=gdpr_basis,
                    last_enriched_at=datetime.utcnow(),
                )
                lead.lead_score = calculate_lead_score(lead)
                session.add(lead)
                await session.commit()
                saved.append(1)

            await _update_job_progress(job_id)

    await asyncio.gather(*[process_domain(d) for d in domains])
    return len(saved)


async def _pending_enrich_lead_ids(config: dict, tenant_id) -> List[int]:
    """Leads einer Kampagne mit Website, die noch nicht per Impressum durchsucht wurden."""
    query_label = (config.get("query") or "").strip()
    async with AsyncSessionLocal() as session:
        query = select(Lead.id).where(
            Lead.tenant_id == tenant_id,
            Lead.website.isnot(None),
            tags_exclude_enrich_attempted(),
        )
        if query_label:
            query = query.where(lead_search_query_equals(query_label))
        result = await session.execute(query)
        return [row[0] for row in result.all()]


async def _resume_google_places_enrich(job_id: int, job: ScrapeJob) -> int:
    """Nur Impressum-Phase fortsetzen – kein erneutes Google-Scraping."""
    config = job.config or {}
    enrich_fields = _resolve_enrich_fields(config)
    if not enrich_fields:
        return 0

    lead_ids = await _pending_enrich_lead_ids(config, job.tenant_id)
    start_progress = int(config.get("resume_progress") or config.get("places_count") or 0)

    async with AsyncSessionLocal() as session:
        j = await session.get(ScrapeJob, job_id)
        j.total = start_progress + len(lead_ids)
        j.progress = start_progress
        await session.commit()

    if not lead_ids:
        await _update_job_config(job_id, {
            "message": "Alle Leads dieser Kampagne bereits angereichert",
            "pipeline_phase": "done",
        })
        return 0

    await _update_job_config(job_id, {
        "pipeline_phase": "enrich",
        "enrich_total": len(lead_ids),
        "enrich_done": 0,
        "message": f"E-Mail-Suche wird fortgesetzt: 0 / {len(lead_ids)} Websites",
    })

    use_pw = config.get("use_playwright", True)
    stats = await _enrich_leads_by_ids(
        job_id, lead_ids, enrich_fields, use_playwright=use_pw,
    )
    await _update_job_config(job_id, stats)
    return stats.get("emails_found", 0)


def _google_places_summary(config: dict, companies_saved: int) -> dict:
    """Abschluss-Kennzahlen für Discover-Läufe (UI)."""
    places_found = int(config.get("places_found") or config.get("places_count") or companies_saved)
    websites = int(config.get("websites_count") or 0)
    emails = int(config.get("emails_found") or 0)
    return {
        "companies_saved": companies_saved,
        "places_found": places_found,
        "websites_scanned": websites,
        "emails_found": emails,
        "without_email": max(0, places_found - emails),
        "max_results_requested": int(config.get("max_results_requested") or config.get("places_target") or 0),
    }


async def _run_google_places(job_id: int, job: ScrapeJob) -> int:
    from app.services.discover_service import collect_discover, checkpoint

    config = job.config or {}
    if config.get('resume_enrich_only') and not config.get('discover'):
        return await _resume_google_places_enrich(job_id, job)
    state = await collect_discover(job)
    enrich_fields = _resolve_enrich_fields(config)
    async with AsyncSessionLocal() as session:
        lead_ids = list((await session.execute(select(Lead.id).where(
            Lead.tenant_id == job.tenant_id, Lead.id.in_(state.get('new_lead_ids', [])),
            Lead.website.isnot(None), tags_exclude_enrich_attempted(),
        ))).scalars()) if enrich_fields else []
        current = await session.get(ScrapeJob, job_id, with_for_update=True)
        _assert_worker(current)
        current.total = state['unique_found'] + len(lead_ids)
        current.progress = state['unique_found']
        await session.commit()
    stats = {'emails_found': 0, 'processed': 0}
    if lead_ids:
        await _update_job_config(job_id, {'pipeline_phase': 'enrich', 'enrich_total': len(lead_ids), 'enrich_done': 0})
        stats = await _enrich_leads_by_ids(job_id, lead_ids, enrich_fields,
                                         use_playwright=config.get('use_playwright', True))
    # Resume must report the entire run, not only the last pending batch.
    async with AsyncSessionLocal() as session:
        run_rows = (await session.execute(select(Lead.email, Lead.website, Lead.tags).where(
            Lead.tenant_id == job.tenant_id, Lead.id.in_(state.get('new_lead_ids', [])),
        ))).all()
    stats['emails_found'] = sum(1 for email, _website, _tags in run_rows if email)
    stats['processed'] = sum(1 for _email, _website, tags in run_rows if 'enrich-attempted' in (tags or []))
    websites_scanned = sum(1 for _email, website, tags in run_rows if website and 'enrich-attempted' in (tags or []))
    stats['enrich_done'] = stats['processed']
    state['phase'] = 'done'
    await checkpoint(job_id, config.get('_worker_token'), state)
    reason = state['stop_reason']
    explanations = {
        'target_reached': 'Trefferziel erreicht.',
        'request_budget_exhausted': 'Suchbudget erreicht; das angefragte Großvolumenziel wurde nicht zugesagt.',
        'search_exhausted': 'Die geplanten Suchen sind ausgeschöpft; weitere Treffer wurden nicht geliefert.',
    }
    await _update_job_config(job_id, {
        **stats, 'pipeline_phase': 'done',
        'summary': {**_google_places_summary({**config, **stats, 'places_found': state['unique_found'],
                                             'websites_count': websites_scanned, 'max_results_requested': state['target']}, state['saved_new']),
                    'duplicates': state['duplicates'], 'stop_reason': reason,
                    'provider_requests_used': state['provider_requests_used'], 'target_reached': reason == 'target_reached'},
        'message': f"{state['saved_new']} neu gespeichert, {state['duplicates']} bereits vorhanden. {explanations.get(reason, '')}",
    })
    return state['saved_new']


LEAD_ENRICH_TIMEOUT_SEC = settings.enrich_timeout_sec
ENRICH_LEAD_HARD_TIMEOUT_SEC = settings.enrich_lead_hard_timeout_sec


async def _mark_enrich_lead_error(lead_id: int, status: str = "timeout") -> None:
    try:
        async with AsyncSessionLocal() as session:
            await _require_active_worker(session)
            lead = await session.get(Lead, lead_id)
            if not lead:
                return
            tags = list(lead.tags or [])
            if "enrich-attempted" not in tags:
                tags.append("enrich-attempted")
            if "enrich-no-email" not in tags:
                tags.append("enrich-no-email")
            lead.tags = tags
            custom = dict(lead.custom_fields or {})
            custom["enrich_status"] = status
            lead.custom_fields = custom
            await session.commit()
    except Exception:
        pass


async def _enrich_single_lead(
    job_id: int,
    lead_id: int,
    enrich_fields: frozenset,
    use_playwright: bool,
    playwright_only: bool,
    track_email: bool,
    emails_lock: asyncio.Lock,
    stats: dict,
    enrich_total: int = 0,
) -> None:
    async with AsyncSessionLocal() as session:
        await _require_active_worker(session, lock=False)
        lead = await session.get(Lead, lead_id)
        if not lead or not lead.website:
            return

        async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
            data = await asyncio.wait_for(
                scrape_website(
                    lead.website,
                    client,
                    use_playwright_fallback=use_playwright,
                    playwright_only=playwright_only,
                ),
                timeout=LEAD_ENRICH_TIMEOUT_SEC,
            )

        await _require_active_worker(session)
        found_email = _merge_impressum(lead, data, enrich_fields)
        if track_email and found_email:
            async with emails_lock:
                stats["emails_found"] += 1
        if data.scrape_method == "playwright" and (found_email or data.phone):
            async with emails_lock:
                stats["playwright_hits"] += 1

        tags = list(lead.tags or [])
        if "enrich-attempted" not in tags:
            tags.append("enrich-attempted")
        if found_email and "impressum-enriched" not in tags:
            tags.append("impressum-enriched")
        elif not found_email and "enrich-no-email" not in tags:
            tags.append("enrich-no-email")
        lead.tags = tags

        custom = dict(lead.custom_fields or {})
        custom["enrich_status"] = "found_email" if (track_email and found_email) else "no_email"
        custom["scrape_method"] = data.scrape_method
        if "impressum_url" in enrich_fields and data.impressum_url:
            custom["impressum_url"] = data.impressum_url
        lead.custom_fields = custom

        lead.lead_score = calculate_lead_score(lead)
        lead.last_enriched_at = datetime.utcnow()
        await session.commit()
        async with emails_lock:
            stats["processed"] += 1
            if stats["processed"] % 5 == 0:
                await _update_job_config(job_id, {
                    "emails_found": stats["emails_found"],
                    "processed": stats["processed"],
                    "enrich_done": stats["processed"],
                    "playwright_hits": stats["playwright_hits"],
                    "pipeline_phase": "enrich",
                    "message": (
                        f"E-Mail-Suche: {stats['processed']} / {enrich_total} Websites · "
                        f"{stats['emails_found']} E-Mails bisher"
                        if enrich_total
                        else f"{stats['emails_found']} E-Mails bisher"
                    ),
                })


async def _enrich_leads_by_ids(
    job_id: int,
    lead_ids: List[int],
    enrich_fields: Optional[frozenset] = None,
    use_playwright: bool = True,
    playwright_only: bool = False,
) -> dict:
    """Reichert Leads per Impressum an. Gibt Statistik zurück."""
    if enrich_fields is None:
        async with AsyncSessionLocal() as session:
            job = await session.get(ScrapeJob, job_id)
            enrich_fields = _resolve_enrich_fields(job.config if job else {}) or ENRICH_FIELD_KEYS
            if job and job.config.get("use_playwright") is False:
                use_playwright = False
            if job and job.config.get("playwright_only"):
                playwright_only = True

    track_email = "email" in enrich_fields
    stats = {"emails_found": 0, "processed": 0, "playwright_hits": 0}
    emails_lock = asyncio.Lock()
    semaphore = asyncio.Semaphore(settings.playwright_max_concurrent)

    enrich_total = len(lead_ids)
    async with AsyncSessionLocal() as session:
        job_row = await session.get(ScrapeJob, job_id)
        if job_row and job_row.config:
            enrich_total = int(job_row.config.get("enrich_total") or enrich_total)

    async def enrich_one(lead_id: int) -> None:
        async with semaphore:
            await asyncio.sleep(settings.request_delay_ms / 1000)
            try:
                await asyncio.wait_for(
                    _enrich_single_lead(
                        job_id,
                        lead_id,
                        enrich_fields,
                        use_playwright,
                        playwright_only,
                        track_email,
                        emails_lock,
                        stats,
                        enrich_total=enrich_total,
                    ),
                    timeout=ENRICH_LEAD_HARD_TIMEOUT_SEC,
                )
            except asyncio.TimeoutError:
                await _mark_enrich_lead_error(lead_id, status="timeout")
            except Exception:
                await _mark_enrich_lead_error(lead_id, status="error")
            finally:
                await _update_job_progress(job_id)

    await asyncio.gather(*[enrich_one(lid) for lid in lead_ids])
    await _update_job_config(job_id, {
        "enrich_done": stats["processed"],
        "emails_found": stats["emails_found"],
        "processed": stats["processed"],
        "playwright_hits": stats["playwright_hits"],
    })
    return stats


async def _run_bulk_enrich(job_id: int, job: ScrapeJob) -> int:
    """E-Mails für Leads ohne E-Mail nachladen – überspringt bereits durchsuchte."""
    config = job.config
    only_without_email = config.get("only_without_email", True)
    source_filter = config.get("source")
    retry = config.get("retry", False)

    async with AsyncSessionLocal() as session:
        query = select(Lead.id).where(
            Lead.tenant_id == job.tenant_id,
            Lead.website.isnot(None),
        )
        if only_without_email:
            query = query.where(Lead.email.is_(None))
        if source_filter:
            query = query.where(Lead.source == DataSource(source_filter))
        if not retry:
            query = query.where(
                or_(
                    Lead.tags.is_(None),
                    not_(cast(Lead.tags, String).like('%"enrich-attempted"%')),
                )
            )
        result = await session.execute(query)
        lead_ids = [row[0] for row in result.all()]

        j = await session.get(ScrapeJob, job_id)
        j.total = len(lead_ids)
        await session.commit()

    if not lead_ids:
        await _update_job_config(job_id, {
            "emails_found": 0,
            "processed": 0,
            "message": "Alle Leads bereits durchsucht – keine neuen Kandidaten",
        })
        return 0

    stats = await _enrich_leads_by_ids(
        job_id,
        lead_ids,
        use_playwright=config.get("use_playwright", True),
        playwright_only=config.get("playwright_only", False),
    )
    await _update_job_config(job_id, stats)
    return stats["emails_found"]


ENRICH_FIELD_KEYS = frozenset({
    "email", "phone", "company_name", "legal_form", "street", "postal_code",
    "city", "bundesland", "handelsregister_number", "ust_id", "geschaeftsfuehrer",
    "impressum_url",
})


def _resolve_enrich_fields(config: dict) -> Optional[frozenset]:
    """Gibt gesetzte Impressum-Felder zurück, oder None wenn Anreicherung aus."""
    with_email = config.get("with_email", True)
    if with_email and not config.get("enrich_impressum", True):
        pass
    elif not config.get("enrich_impressum", True):
        return None

    if with_email:
        fields = set(f for f in (config.get("enrich_fields") or []) if f in ENRICH_FIELD_KEYS)
        fields.add("email")
        return frozenset(fields)

    raw = config.get("enrich_fields")
    if raw:
        fields = frozenset(f for f in raw if f in ENRICH_FIELD_KEYS)
        return fields if fields else None
    return ENRICH_FIELD_KEYS


def _merge_impressum(lead: Lead, data: ImpressumData, fields: Optional[frozenset] = None) -> bool:
    """Impressum-Daten in Lead mergen. Returns True wenn E-Mail gefunden."""
    if fields is None:
        fields = ENRICH_FIELD_KEYS
    changed = False

    if "email" in fields and data.email and not lead.email:
        lead.email = data.email
        changed = True
    if "phone" in fields and data.phone and not lead.phone:
        lead.phone = data.phone
    if "company_name" in fields and data.company_name and (not lead.company_name or lead.company_name == "Unbekannt"):
        lead.company_name = data.company_name
    if "legal_form" in fields and data.legal_form and not lead.legal_form:
        lead.legal_form = data.legal_form
    if "street" in fields and data.street and not lead.street:
        lead.street = data.street
    if "postal_code" in fields and data.postal_code and not lead.postal_code:
        lead.postal_code = data.postal_code
    if "city" in fields and data.city and not lead.city:
        lead.city = data.city
    if "bundesland" in fields and data.bundesland and not lead.bundesland:
        lead.bundesland = data.bundesland
    if "handelsregister_number" in fields and data.handelsregister_number and not lead.handelsregister_number:
        lead.handelsregister_number = data.handelsregister_number
    if "ust_id" in fields and data.ust_id and not lead.ust_id:
        lead.ust_id = data.ust_id
    if "geschaeftsfuehrer" in fields and data.geschaeftsfuehrer and not lead.geschaeftsfuehrer:
        lead.geschaeftsfuehrer = data.geschaeftsfuehrer

    if "impressum_url" in fields and data.impressum_url:
        custom = dict(lead.custom_fields or {})
        custom["impressum_url"] = data.impressum_url
        lead.custom_fields = custom

    return changed


def website_to_domain(website: str) -> Optional[str]:
    try:
        parsed = urlparse(website if "://" in website else f"https://{website}")
        domain = parsed.netloc.lower().removeprefix("www.")
        return domain or None
    except Exception:
        return None


async def _run_lead_import(db: AsyncSession, job: ScrapeJob) -> int:
    """Excel/CSV-Import mit Spalten-Mapping (LeadImportModal)."""
    from app.models.lead import LeadStatus

    config = job.config or {}
    staging_path = config.get("staging_path")
    encoded = config.get("file_content_b64")
    if staging_path:
        try:
            raw = await asyncio.to_thread(read_staging_file, staging_path)
        except OSError as exc:
            raise ValueError("Import-Datei nicht mehr verfügbar — bitte erneut hochladen.") from exc
    elif encoded:
        try:
            raw = base64.b64decode(encoded)
        except Exception as exc:
            raise ValueError("Import-Datei konnte nicht gelesen werden.") from exc
    else:
        raise ValueError("Import-Datei nicht mehr verfügbar — bitte erneut hochladen.")

    filename = config.get("filename") or "import.csv"
    try:
        df = await asyncio.to_thread(parse_file_for_execute, raw, filename)
    finally:
        if staging_path:
            await asyncio.to_thread(delete_staging_file, staging_path)
    job.total = len(df)
    job.progress = 0
    job.config = {
        **config,
        "pipeline_phase": "parsing",
        "last_progress_at": progress_heartbeat(),
    }
    await db.commit()

    status_raw = config.get("status", "new")
    try:
        status = LeadStatus(status_raw)
    except ValueError:
        status = LeadStatus.NEW

    job_id = job.id

    async def on_progress(current: int, total: int, stats: dict) -> None:
        async with AsyncSessionLocal() as session:
            j = await session.get(ScrapeJob, job_id)
            if not j:
                return
            j.progress = current
            j.total = total
            phase = "importing" if current > 0 else "preparing"
            j.config = {
                **(j.config or {}),
                **stats,
                "pipeline_phase": phase,
                "last_progress_at": progress_heartbeat(),
            }
            await session.commit()

    await on_progress(0, len(df), {})

    imported, skipped, dup_skip, invalid_email, gid, gname, lead_ids = await execute_import(
        db,
        job.tenant_id,
        df,
        column_mapping=config.get("column_mapping") or {},
        status=status,
        industry=config.get("industry"),
        destination=config.get("destination", "all"),
        group_id=config.get("group_id"),
        group_name=config.get("group_name"),
        gdpr_legal_basis=config.get(
            "gdpr_legal_basis",
            "Berechtigtes Interesse (Art. 6 Abs. 1 lit. f DSGVO) – B2B-Kontakt",
        ),
        defer_group_assignment=bool(config.get("defer_group_assignment")),
        progress_hook=on_progress,
    )

    deferred = bool(config.get("defer_group_assignment")) and config.get("destination") != "all"
    import_result = {
        "imported": imported,
        "skipped": skipped,
        "duplicates_skipped": dup_skip,
        "invalid_email_skipped": invalid_email,
        "group_id": gid,
        "group_name": gname,
        "imported_lead_ids": lead_ids,
        "group_deferred": deferred,
    }

    async with AsyncSessionLocal() as session:
        j = await session.get(ScrapeJob, job_id)
        if j:
            j.config = {
                **(j.config or {}),
                **import_result,
                "import_result": import_result,
                "pipeline_phase": "done",
                "last_progress_at": progress_heartbeat(),
            }
            j.progress = j.total
            await session.commit()

    return imported


async def _run_csv_import(db: AsyncSession, job: ScrapeJob) -> int:
    config = job.config
    csv_content = config.get("csv_content", "")
    source_type = config.get("source_type", "csv_import")
    tags = config.get("tags", [])
    gdpr_basis = config.get("gdpr_legal_basis", "")

    df = pd.read_csv(StringIO(csv_content))
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

    column_map = {
        "company": "company_name",
        "company_name": "company_name",
        "unternehmen": "company_name",
        "firma": "company_name",
        "organization": "company_name",
        "email": "email",
        "e-mail": "email",
        "mail": "email",
        "email_address": "email",
        "phone": "phone",
        "telefon": "phone",
        "website": "website",
        "webseite": "website",
        "url": "website",
        "linkedin": "linkedin_url",
        "linkedin_url": "linkedin_url",
        "linkedin_profile": "linkedin_url",
        "first_name": "first_name",
        "last_name": "last_name",
        "vorname": "first_name",
        "nachname": "last_name",
        "name": "contact_name",
        "contact_name": "contact_name",
        "ansprechpartner": "contact_name",
        "title": "contact_role",
        "position": "contact_role",
        "job_title": "contact_role",
        "industry": "industry",
        "branche": "industry",
        "city": "city",
        "stadt": "city",
        "location": "city",
        "postal_code": "postal_code",
        "plz": "postal_code",
        "zip": "postal_code",
        "bundesland": "bundesland",
        "state": "bundesland",
        "region": "bundesland",
        "street": "street",
        "straße": "street",
        "address": "street",
        "employees": "employee_count",
        "mitarbeiter": "employee_count",
        "company_size": "employee_range",
    }

    job.total = len(df)
    count = 0
    source = DataSource.LINKEDIN_EXPORT if source_type == "linkedin_export" else DataSource.CSV_IMPORT
    batch_seen: set = set()
    batch_cache: dict = {}

    for _, row in df.iterrows():
        lead_data: dict = {}
        for col in df.columns:
            mapped = column_map.get(col, col)
            val = row[col]
            if pd.notna(val):
                lead_data[mapped] = str(val).strip() if not isinstance(val, (int, float)) else val

        if "first_name" in lead_data or "last_name" in lead_data:
            fn = lead_data.pop("first_name", "")
            ln = lead_data.pop("last_name", "")
            lead_data["contact_name"] = f"{fn} {ln}".strip()

        if not lead_data.get("company_name"):
            job.progress += 1
            continue

        if lead_data.get("email"):
            lead_data["email"] = normalize_email(lead_data.get("email"))

        dup_id = await find_existing_lead_id(
            db,
            job.tenant_id,
            email=lead_data.get("email"),
            website=lead_data.get("website"),
            company_name=lead_data.get("company_name"),
            postal_code=lead_data.get("postal_code"),
            cache=batch_cache,
            batch_seen=batch_seen,
        )
        if dup_id is not None:
            job.progress += 1
            continue

        lead = Lead(
            tenant_id=job.tenant_id,
            company_name=lead_data.get("company_name", "Unbekannt"),
            email=lead_data.get("email"),
            phone=lead_data.get("phone"),
            website=lead_data.get("website"),
            linkedin_url=lead_data.get("linkedin_url"),
            contact_name=lead_data.get("contact_name"),
            contact_role=lead_data.get("contact_role"),
            industry=lead_data.get("industry"),
            street=lead_data.get("street"),
            postal_code=str(lead_data.get("postal_code", "")).replace(".0", "") or None,
            city=lead_data.get("city"),
            bundesland=lead_data.get("bundesland"),
            employee_count=int(lead_data["employee_count"]) if lead_data.get("employee_count") else None,
            employee_range=lead_data.get("employee_range"),
            source=source,
            tags=tags,
            gdpr_legal_basis=gdpr_basis,
        )
        lead.lead_score = calculate_lead_score(lead)
        db.add(lead)
        await db.flush()
        register_batch_key(
            batch_seen,
            batch_cache,
            lead.id,
            email=lead.email,
            website=lead.website,
            company_name=lead.company_name,
            postal_code=lead.postal_code,
        )
        count += 1
        job.progress += 1

    await db.commit()
    return count


def build_website(domain: str) -> str:
    domain = normalize_domain(domain)
    return f"https://{domain}"


def _types_to_industry(types: list) -> Optional[str]:
    type_map = {
        "software_company": "Software & IT",
        "electronics_store": "Elektronik",
        "lawyer": "Rechtsberatung",
        "accounting": "Steuerberatung & Buchhaltung",
        "real_estate_agency": "Immobilien",
        "insurance_agency": "Versicherungen",
        "bank": "Finanzdienstleistungen",
        "hospital": "Gesundheitswesen",
        "restaurant": "Gastronomie",
        "store": "Einzelhandel",
        "manufacturer": "Produktion & Fertigung",
        "general_contractor": "Bau & Handwerk",
        "marketing_agency": "Marketing & Werbung",
        "consulting": "Unternehmensberatung",
    }
    for t in types:
        if t in type_map:
            return type_map[t]
    return types[0].replace("_", " ").title() if types else None


async def create_and_run_job(
    db: AsyncSession,
    job_type: JobType,
    config: dict,
    tenant_id,
    *,
    scheduled_start_at: Optional[datetime] = None,
) -> ScrapeJob:
    if job_type == JobType.GOOGLE_PLACES:
        from app.core.exceptions import AppError
        from app.schemas.lead import GooglePlacesRequest
        from app.services.discover_service import initial_discover_state
        from pydantic import ValidationError
        if not settings.google_places_api_key.strip():
            raise AppError("Die Unternehmenssuche ist derzeit nicht eingerichtet. Es wurde kein Discover-Credit berechnet.", code="places_not_configured", status_code=503)
        try:
            config = GooglePlacesRequest.model_validate(config).model_dump()
        except ValidationError as exc:
            raise AppError("Bitte Branchen, Ort und Trefferziel prüfen.", code="invalid_discover_request", status_code=422) from exc
        config['discover'] = initial_discover_state(config)

    # Every entry point (API, Home Agent, retry and scheduled collection) reserves
    # its credit in the same transaction as the job, before dispatch starts.
    from app.billing.plans import COLLECTION_JOB_TYPES
    from app.models.tenant import Tenant
    from app.services.billing_service import assert_collection_job_allowed, consume_discover_job

    if job_type.value in COLLECTION_JOB_TYPES:
        workspace = (await db.execute(
            select(Tenant).where(Tenant.id == tenant_id).with_for_update()
            .execution_options(populate_existing=True)
        )).scalar_one_or_none()
        if workspace is None:
            from app.core.exceptions import AppError
            raise AppError("Workspace nicht gefunden", status_code=404)
        await assert_collection_job_allowed(db, tenant_id, job_type)
        before_monthly = int(workspace.discover_used or 0)
        await consume_discover_job(db, tenant_id, job_type)
        if job_type == JobType.GOOGLE_PLACES:
            config['discover_credit'] = {'charged': True, 'refunded': False,
                'bucket': 'monthly' if int(workspace.discover_used or 0) > before_monthly else 'bonus',
                'period': str(workspace.billing_period_start)}

    job = ScrapeJob(
        job_type=job_type,
        config=config,
        status=JobStatus.PENDING,
        tenant_id=tenant_id,
        scheduled_start_at=scheduled_start_at,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    if scheduled_start_at and scheduled_start_at > datetime.utcnow():
        return job

    asyncio.create_task(run_job(job.id))
    return job
