"""Offline integration: real SQLite commits; no paid provider calls."""
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, patch
from pydantic import ValidationError
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.core.config import settings
from app.core.database import Base
from app.core.exceptions import AppError
from app.core.tenant import TenantContext
from app.models.job import ScrapeJob, JobStatus, JobType
from app.models.lead import Lead
from app.models.tenant import Tenant
from app.schemas.lead import GooglePlacesRequest
from app.scrapers.google_places import PlacesPage, PlaceResult
from app.services import discover_service, job_runner
from app.services.billing_service import activate_tenant_plan


def place(n):
    return PlaceResult(company_name=f'Firma {n}', place_id=f'place-{n}', country_code='DE')


class DiscoverRequestTests(unittest.TestCase):
    def test_multi_industry_and_legacy_validation(self):
        request = GooglePlacesRequest(queries=[' Transport ', 'transport', 'Software'], max_results=60000)
        self.assertEqual(request.queries, ['Transport', 'Software'])
        self.assertEqual(request.query, 'Transport')
        self.assertEqual(GooglePlacesRequest(query='Bau').queries, ['Bau'])
        for body in ({'queries': []}, {'query': ' '}, {'query': 'Bau', 'max_results': 60001}, {'queries': ['aa'] * 11}):
            with self.assertRaises(ValidationError):
                GooglePlacesRequest(**body)

    def test_each_industry_precedes_expanded_synonyms(self):
        state = discover_service.initial_discover_state(GooglePlacesRequest(queries=['Transport', 'Software']).model_dump())
        self.assertEqual([q['industry'] for q in state['query_plan'][:2]], ['Transport', 'Software'])
        self.assertEqual(state['maximum_raw_results'], 600)
        self.assertEqual(state['credit_cost'], 1)


class DiscoverPipelineTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.engine = create_async_engine('sqlite+aiosqlite:///' + str(Path(self.temp.name) / 'qa.db'))
        async with self.engine.begin() as db:
            await db.run_sync(Base.metadata.create_all)
        self.Session = async_sessionmaker(self.engine, expire_on_commit=False)
        self.tid = uuid.uuid4()
        async with self.Session() as db:
            tenant = Tenant(id=self.tid, slug='discover-qa', name='QA')
            activate_tenant_plan(tenant, 'growth')
            tenant.bonus_discover_credits = 0
            db.add(tenant)
            await db.commit()
        self.patches = [patch.object(job_runner, 'AsyncSessionLocal', self.Session),
                        patch.object(discover_service, 'AsyncSessionLocal', self.Session),
                        patch.object(settings, 'google_places_api_key', 'offline-test-key'),
                        patch.object(discover_service.asyncio, 'sleep', AsyncMock())]
        for p in self.patches:
            p.start()

    async def asyncTearDown(self):
        for p in reversed(self.patches):
            p.stop()
        await self.engine.dispose()
        self.temp.cleanup()

    async def new_job(self, **overrides):
        config = {'query': 'Spedition', 'location': 'Deutschland', 'deep_search': False,
                  'with_email': False, 'enrich_impressum': False, 'enrich_fields': [], **overrides}
        async with self.Session() as db:
            job = await job_runner.create_and_run_job(db, JobType.GOOGLE_PLACES, config, self.tid,
                  scheduled_start_at=datetime.utcnow() + timedelta(days=1))
            return job.id

    async def snapshot(self, jid):
        async with self.Session() as db:
            return (await db.get(ScrapeJob, jid), (await db.get(Tenant, self.tid)).discover_used,
                    (await db.execute(select(func.count(Lead.id)))).scalar())

    async def test_missing_key_never_charges_or_creates_job(self):
        with patch.object(settings, 'google_places_api_key', ''):
            with self.assertRaises(AppError) as error:
                await self.new_job()
        self.assertEqual(error.exception.code, 'places_not_configured')
        async with self.Session() as db:
            self.assertEqual((await db.get(Tenant, self.tid)).discover_used, 0)
            self.assertEqual((await db.execute(select(func.count(ScrapeJob.id)))).scalar(), 0)

    async def test_provider_denied_refunds_exactly_once(self):
        jid = await self.new_job()
        with patch.object(discover_service, 'fetch_discover_page', AsyncMock(side_effect=AppError(
            'Datenquelle nicht freigeschaltet', code='places_not_authorized', status_code=503))):
            await job_runner.run_job(jid)
        await discover_service.refund_failed_discover(jid)
        job, used, count = await self.snapshot(jid)
        self.assertEqual(job.status, JobStatus.FAILED)
        self.assertEqual(job.config['error_code'], 'places_not_authorized')
        self.assertTrue(job.config['discover_credit']['refunded'])
        self.assertEqual((used, count), (0, 0))

    async def test_partial_failure_resumes_same_paid_run_and_cursor(self):
        jid = await self.new_job(max_results=100)
        with patch.object(discover_service, 'fetch_discover_page', AsyncMock(side_effect=[
            PlacesPage([place(1), place(2)], 'page-two'), AppError('Temporary', code='places_unavailable', status_code=503)])):
            await job_runner.run_job(jid)
        job, used, count = await self.snapshot(jid)
        self.assertEqual((job.status, used, count), (JobStatus.FAILED, 1, 2))
        self.assertEqual(job.config['discover']['page_token'], 'page-two')
        from app.api.routes import restart_job
        with patch.object(job_runner, 'run_job', AsyncMock()):
            async with self.Session() as db:
                resumed = await restart_job(jid, False, db, TenantContext(self.tid, 'discover-qa', 'QA'))
                self.assertEqual(resumed.id, jid)
        async def continuation(*args, **kwargs):
            self.assertEqual(kwargs['page_token'], 'page-two')
            return PlacesPage([place(2), place(3)], None)
        with patch.object(discover_service, 'fetch_discover_page', AsyncMock(side_effect=continuation)):
            await job_runner.run_job(jid)
        job, used, count = await self.snapshot(jid)
        self.assertEqual((job.status, used, count), (JobStatus.COMPLETED, 1, 3))
        self.assertEqual(job.config['discover']['saved_new'], 3)
        self.assertEqual(job.config['discover']['stop_reason'], 'search_exhausted')

    async def test_repeat_search_deduplicates_tenant_inventory(self):
        with patch.object(discover_service, 'fetch_discover_page', AsyncMock(return_value=PlacesPage([place(1)], None))):
            first = await self.new_job()
            await job_runner.run_job(first)
            second = await self.new_job()
            await job_runner.run_job(second)
        job, used, count = await self.snapshot(second)
        self.assertEqual((used, count), (2, 1))
        self.assertEqual(job.results_count, 0)
        self.assertEqual(job.config['discover']['duplicates'], 1)

    async def test_geocoding_failure_never_broadens_radius(self):
        jid = await self.new_job(location='Frankfurt', radius_km=25)
        with patch.object(discover_service, 'geocode_location_required', AsyncMock(side_effect=AppError(
            'Ort konnte nicht aufgelöst werden', code='geocoding_failed', status_code=503))), \
             patch.object(discover_service, 'fetch_discover_page', AsyncMock()) as provider:
            await job_runner.run_job(jid)
            provider.assert_not_awaited()
        job, used, count = await self.snapshot(jid)
        self.assertEqual((used, count), (0, 0))
        self.assertEqual(job.config['error_code'], 'geocoding_failed')

    async def test_large_target_obeys_shared_hard_budget(self):
        jid = await self.new_job(queries=[f'Branche {n}' for n in range(10)], max_results=60000, deep_search=True)
        calls = 0
        async def provider(*args, **kwargs):
            nonlocal calls
            calls += 1
            return PlacesPage([place(calls * 20 + n) for n in range(20)], f'token-{calls}')
        with patch.object(discover_service, 'fetch_discover_page', AsyncMock(side_effect=provider)):
            await job_runner.run_job(jid)
        job, used, count = await self.snapshot(jid)
        self.assertEqual((calls, used, count), (30, 1, 600))
        self.assertEqual(job.config['discover']['stop_reason'], 'request_budget_exhausted')
        self.assertFalse(job.config['summary']['target_reached'])
        self.assertEqual(job.config['discover']['target'], 60000)

    async def test_stale_monitor_never_overwrites_newer_checkpoint(self):
        from app.services.job_recovery import mark_job_interrupted
        jid = await self.new_job()
        async with self.Session() as db:
            job = await db.get(ScrapeJob, jid)
            job.status = JobStatus.RUNNING
            job.config = {**job.config, '_worker_token': 'active', 'last_progress_at': (datetime.utcnow() - timedelta(minutes=10)).isoformat()}
            await db.commit()
        async with self.Session() as monitor:
            old = await monitor.get(ScrapeJob, jid)
            state = dict(old.config['discover'])
            state['provider_requests_used'] = 9
            state['query_index'] = 2
            await discover_service.checkpoint(jid, 'active', state)
            self.assertFalse(await mark_job_interrupted(monitor, old, 'stale monitor snapshot'))
        job, _, _ = await self.snapshot(jid)
        self.assertEqual(job.status, JobStatus.RUNNING)
        self.assertEqual(job.config['discover']['provider_requests_used'], 9)
        self.assertEqual(job.config['discover']['query_index'], 2)

    async def test_stale_worker_cannot_write_progress_config_or_enrichment(self):
        jid = await self.new_job()
        async with self.Session() as db:
            job = await db.get(ScrapeJob, jid)
            job.status = JobStatus.RUNNING
            job.config = {**job.config, '_worker_token': 'new-worker'}
            lead = Lead(tenant_id=self.tid, company_name='Untouched', website='https://example.test')
            db.add(lead)
            await db.commit()
            lid = lead.id
        with self.assertRaises(AppError):
            await job_runner._update_job_config(jid, {'message': 'stale overwrite'}, worker_token='old-worker')
        with self.assertRaises(AppError):
            await job_runner._update_job_progress(jid, worker_token='old-worker')
        context = job_runner._worker_context.set((jid, 'old-worker'))
        try:
            await job_runner._mark_enrich_lead_error(lid)
            with self.assertRaises(AppError), patch.object(job_runner, 'scrape_website', AsyncMock()) as scrape:
                await job_runner._enrich_single_lead(jid, lid, frozenset({'email'}), False, False, True,
                                                     __import__('asyncio').Lock(), {'emails_found': 0})
            scrape.assert_not_awaited()
        finally:
            job_runner._worker_context.reset(context)
        async with self.Session() as db:
            lead = await db.get(Lead, lid)
            job = await db.get(ScrapeJob, jid)
            self.assertNotIn('enrich-attempted', lead.tags or [])
            self.assertEqual(job.progress, 0)
            self.assertNotEqual(job.config.get('message'), 'stale overwrite')

    async def test_enrichment_resume_preserves_whole_run_statistics(self):
        jid = await self.new_job(with_email=True, enrich_impressum=True, enrich_fields=['email'])
        async with self.Session() as db:
            first = Lead(tenant_id=self.tid, company_name='First', website='https://one.example.test',
                         email='one@example.test', tags=['enrich-attempted'])
            second = Lead(tenant_id=self.tid, company_name='Second', website='https://two.example.test')
            db.add_all([first, second])
            await db.flush()
            first_id, second_id = first.id, second.id
            job = await db.get(ScrapeJob, jid)
            state = dict(job.config['discover'])
            state.update(phase='enrich', unique_found=2, saved_new=2, lead_ids=[first_id, second_id],
                         new_lead_ids=[first_id, second_id], stop_reason='search_exhausted')
            job.config = {**job.config, 'discover': state}
            await db.commit()
        async def enrich(_jid, ids, *args, **kwargs):
            self.assertEqual(ids, [second_id])
            async with self.Session() as db:
                lead = await db.get(Lead, second_id)
                lead.email = 'two@example.test'
                lead.tags = ['enrich-attempted']
                await db.commit()
            return {'emails_found': 1, 'processed': 1}
        with patch.object(job_runner, '_enrich_leads_by_ids', AsyncMock(side_effect=enrich)), \
             patch.object(discover_service, 'fetch_discover_page', AsyncMock()) as provider:
            await job_runner.run_job(jid)
            provider.assert_not_awaited()
        job, _, _ = await self.snapshot(jid)
        self.assertEqual(job.config['summary']['emails_found'], 2)
        self.assertEqual(job.config['summary']['websites_scanned'], 2)
        self.assertEqual(job.config['summary']['companies_saved'], 2)
