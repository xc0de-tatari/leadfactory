"""Bounded Discover runs with durable page checkpoints and tenant-owned results."""
from __future__ import annotations

import asyncio
import copy
from datetime import datetime

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.exceptions import AppError
from app.models.job import JobStatus, ScrapeJob
from app.models.lead import DataSource, Lead
from app.models.tenant import Tenant
from app.scrapers.geocoding import geocode_location_required
from app.scrapers.google_places import expand_queries, fetch_discover_page, _dedupe_key
from app.services.lead_service import calculate_lead_score

DISCOVER_REQUEST_LIMIT = 30
DISCOVER_PAGE_SIZE = 20


def initial_discover_state(config: dict) -> dict:
    queries = config.get('queries') or [config.get('query', '')]
    expansions = [expand_queries(q) if config.get('deep_search', True) else [q] for q in queries]
    # First cover each requested industry, then deepen; one industry cannot spend
    # the entire shared budget before the next industry's first query.
    plan, seen = [], set()
    for depth in range(max(map(len, expansions), default=0)):
        for industry, variants in zip(queries, expansions):
            if depth < len(variants) and variants[depth].casefold() not in seen:
                seen.add(variants[depth].casefold())
                plan.append({'query': variants[depth], 'industry': industry})
    nationwide = config.get('location', '').strip().casefold() in {'deutschland', 'germany', 'de'}
    return {
        'version': 1, 'target': config.get('max_results', 300), 'source_queries': queries,
        'query_plan': plan, 'query_total': len(plan), 'query_index': 0, 'query_page': 0,
        'provider_request_limit': DISCOVER_REQUEST_LIMIT, 'provider_requests_used': 0,
        'provider_pages_succeeded': 0, 'maximum_raw_results': DISCOVER_REQUEST_LIMIT * DISCOVER_PAGE_SIZE,
        'unique_found': 0, 'saved_new': 0, 'duplicates': 0, 'lead_ids': [], 'new_lead_ids': [], 'seen_keys': [],
        'page_token': None, 'page_tokens_seen': [], 'page_size': min(DISCOVER_PAGE_SIZE, config.get('max_results', 300)),
        'radius_km_effective': None if nationwide else config.get('radius_km', 50),
        'location_mode': 'country' if nationwide else 'radius', 'center_coords': None,
        'phase': 'search', 'stop_reason': None, 'credit_cost': 1,
        'budget_note': 'Ein Lauf kostet 1 Discover-Credit und umfasst höchstens 30 Google-Suchseiten (maximal 600 Roh-Treffer). Das Trefferziel ist keine Liefergarantie.',
    }


async def _locked_job(db, job_id, worker_token):
    job = (await db.execute(select(ScrapeJob).where(ScrapeJob.id == job_id).with_for_update())).scalar_one_or_none()
    if not job or job.status != JobStatus.RUNNING or (job.config or {}).get('_worker_token') != worker_token:
        raise AppError('Dieser Suchlauf wurde unterbrochen.', code='discover_interrupted', status_code=409)
    return job


def _attach_state(job, state, message=None):
    job.config = {**(job.config or {}), 'discover': copy.deepcopy(state),
                  'last_progress_at': datetime.utcnow().isoformat(), 'pipeline_phase': 'google_search',
                  'places_found': state['unique_found'], 'places_count': state['unique_found'],
                  'max_results_requested': state['target'],
                  'message': message or f"{state['unique_found']} eindeutige Treffer · {state['saved_new']} neu · {state['duplicates']} vorhanden"}
    job.results_count = state['saved_new']
    job.progress = state['unique_found']
    job.total = min(state['target'], state['maximum_raw_results'])


async def checkpoint(job_id, worker_token, state, message=None):
    async with AsyncSessionLocal() as db:
        job = await _locked_job(db, job_id, worker_token)
        _attach_state(job, state, message)
        await db.commit()


async def save_page(job_id, tenant_id, worker_token, state, places, industry):
    """Leads and the page cursor commit together. Retrying a page cannot duplicate it."""
    async with AsyncSessionLocal() as db:
        await db.execute(select(Tenant.id).where(Tenant.id == tenant_id).with_for_update())
        job = await _locked_job(db, job_id, worker_token)
        seen = set(state['seen_keys'])
        ids = set(state['lead_ids'])
        for place in places:
            if state['unique_found'] >= state['target']:
                break
            key = _dedupe_key(place)
            if key in seen:
                continue
            seen.add(key)
            state['unique_found'] += 1
            # place_id is stable across repeated runs. Existing CRM data, archive
            # status and permission evidence are intentionally preserved.
            existing = None
            if place.place_id:
                existing = (await db.execute(select(Lead).where(
                    Lead.tenant_id == tenant_id,
                    Lead.custom_fields['place_id'].as_string() == place.place_id,
                ).order_by(Lead.id).limit(1))).scalar_one_or_none()
            if existing:
                state['duplicates'] += 1
                ids.add(existing.id)
                continue
            lead = Lead(tenant_id=tenant_id, company_name=place.company_name[:500], industry=industry[:200],
                        phone=(place.phone or '')[:50] or None, website=(place.website or '')[:500] or None,
                        street=(place.street or '')[:300] or None, postal_code=(place.postal_code or '')[:10] or None,
                        city=(place.city or '')[:200] or None, bundesland=(place.bundesland or '')[:100] or None,
                        source=DataSource.GOOGLE_PLACES, source_url=place.google_maps_url,
                        tags=list((job.config or {}).get('tags') or []),
                        gdpr_legal_basis=(job.config or {}).get('gdpr_legal_basis') or None,
                        custom_fields={'place_id': place.place_id, 'search_query': industry, 'discover_run_id': job.id,
                                       'rating': place.rating, 'reviews': place.user_ratings_total})
            lead.lead_score = calculate_lead_score(lead)
            db.add(lead)
            await db.flush()
            ids.add(lead.id)
            state['saved_new'] += 1
            state['new_lead_ids'].append(lead.id)
        state['seen_keys'] = sorted(seen)
        state['lead_ids'] = sorted(ids)
        _attach_state(job, state)
        await db.commit()


async def collect_discover(job: ScrapeJob) -> dict:
    config = job.config or {}
    state = copy.deepcopy(config.get('discover') or initial_discover_state(config))
    worker = config.get('_worker_token')
    state['run_id'] = job.id
    if state['phase'] != 'search':
        return state
    if state['radius_km_effective'] and not state['center_coords']:
        await checkpoint(job.id, worker, state, 'Suchort wird geprüft…')
        state['center_coords'] = list(await geocode_location_required(config.get('location', 'Deutschland')))
        await checkpoint(job.id, worker, state)
    plan = state['query_plan']
    while state['query_index'] < len(plan):
        if state['unique_found'] >= state['target']:
            state['stop_reason'] = 'target_reached'
            break
        if state['provider_requests_used'] >= state['provider_request_limit']:
            state['stop_reason'] = 'request_budget_exhausted'
            break
        item = plan[state['query_index']]
        state['provider_requests_used'] += 1
        # Persist request reservation BEFORE calling the paid provider. A crash
        # or failed response cannot make an automatic resume exceed the budget.
        await checkpoint(job.id, worker, state, f"{item['industry']}: Suchseite {state['provider_requests_used']} / {state['provider_request_limit']}")
        try:
            page = await asyncio.wait_for(fetch_discover_page(
                item['query'], config.get('location', 'Deutschland'), page_token=state['page_token'],
                page_size=state['page_size'], center_coords=state['center_coords'],
                radius_km=state['radius_km_effective'],
            ), timeout=35)
        except asyncio.TimeoutError as exc:
            raise AppError('Die Datenquelle antwortet nicht rechtzeitig. Bereits gespeicherte Treffer bleiben erhalten.', code='places_unavailable', status_code=503) from exc
        state['provider_pages_succeeded'] += 1
        state['query_page'] += 1
        next_token = page.next_page_token
        # Google's per-query coverage is finite; at most three pages per query.
        if next_token and next_token not in state['page_tokens_seen'] and state['query_page'] < 3:
            state['page_tokens_seen'].append(next_token)
            state['page_token'] = next_token
        else:
            state['query_index'] += 1
            state['query_page'] = 0
            state['page_token'] = None
            state['page_tokens_seen'] = []
            state['page_size'] = min(DISCOVER_PAGE_SIZE, max(1, state['target'] - state['unique_found']))
        await save_page(job.id, job.tenant_id, worker, state, page.places, item['industry'])
        await asyncio.sleep(0.3)
    if not state['stop_reason']:
        state['stop_reason'] = 'target_reached' if state['unique_found'] >= state['target'] else 'search_exhausted'
    state['phase'] = 'enrich'
    await checkpoint(job.id, worker, state)
    return state


async def refund_failed_discover(job_id: int) -> None:
    """Refund once if the provider delivered no successful page; keep audit in job."""
    async with AsyncSessionLocal() as db:
        row = await db.get(ScrapeJob, job_id)
        if not row:
            return
        tenant = (await db.execute(select(Tenant).where(Tenant.id == row.tenant_id).with_for_update())).scalar_one()
        job = (await db.execute(select(ScrapeJob).where(ScrapeJob.id == job_id).with_for_update()
                               .execution_options(populate_existing=True))).scalar_one()
        config = copy.deepcopy(job.config or {})
        credit = config.get('discover_credit') or {}
        state = config.get('discover') or {}
        if job.status != JobStatus.FAILED or not credit.get('charged') or credit.get('refunded') or state.get('provider_pages_succeeded', 0):
            return
        if credit.get('bucket') == 'monthly' and credit.get('period') == str(tenant.billing_period_start):
            tenant.discover_used = max(0, int(tenant.discover_used or 0) - 1)
        else:
            tenant.bonus_discover_credits = int(tenant.bonus_discover_credits or 0) + 1
        credit['refunded'] = True
        config['discover_credit'] = credit
        job.config = config
        await db.commit()


async def resume_discover_job(db, job_id: int, tenant_id):
    """Continue the paid run/cursor, without buying another collection credit."""
    from app.services.billing_service import assert_billing_active
    tenant = (await db.execute(select(Tenant).where(Tenant.id == tenant_id).with_for_update())).scalar_one()
    assert_billing_active(tenant)
    job = (await db.execute(select(ScrapeJob).where(ScrapeJob.id == job_id, ScrapeJob.tenant_id == tenant_id)
                           .with_for_update().execution_options(populate_existing=True))).scalar_one()
    if job.status not in (JobStatus.FAILED, JobStatus.CANCELLED):
        raise AppError('Dieser Suchlauf kann aktuell nicht fortgesetzt werden.', code='discover_not_resumable', status_code=409)
    config = copy.deepcopy(job.config or {})
    if not config.get('discover') or (config.get('discover_credit') or {}).get('refunded'):
        raise AppError('Bitte einen neuen Suchlauf starten.', code='discover_restart_required', status_code=409)
    config.pop('dispatch_attempted', None)
    config.pop('error_code', None)
    config['_worker_token'] = None
    config['last_progress_at'] = datetime.utcnow().isoformat()
    config['interrupted'] = False
    job.config = config
    job.status = JobStatus.PENDING
    job.error_message = None
    job.completed_at = None
    job.scheduled_start_at = None
    await db.commit()
    await db.refresh(job)
    from app.services.job_runner import run_job
    asyncio.create_task(run_job(job.id))
    return job
