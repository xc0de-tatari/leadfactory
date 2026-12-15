"""Collection quota persistence and worker claims; synthetic database, no API calls."""
import asyncio
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, patch

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api.routes import restart_job, start_google_places
from app.core.database import Base
from app.core.exceptions import AppError
from app.core.tenant import TenantContext
from app.models.job import JobStatus, JobType, ScrapeJob
from app.models.tenant import Tenant
from app.schemas.lead import GooglePlacesRequest
from app.services.billing_service import activate_tenant_plan
from app.services import job_runner


class CollectionBillingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.key_patch = patch.object(job_runner.settings, 'google_places_api_key', 'offline-test-key')
        self.key_patch.start()
        self.temp = tempfile.TemporaryDirectory()
        self.engine = create_async_engine('sqlite+aiosqlite:///' + str(Path(self.temp.name) / 'test.db'))
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.Session = async_sessionmaker(self.engine, expire_on_commit=False)
        self.tid = uuid.uuid4()
        self.ctx = TenantContext(tenant_id=self.tid, slug='quota', name='QA')
        async with self.Session() as db:
            tenant = Tenant(id=self.tid, slug='quota', name='QA')
            activate_tenant_plan(tenant, 'starter')
            tenant.bonus_discover_credits = 0
            db.add(tenant)
            await db.commit()

    async def asyncTearDown(self):
        await self.engine.dispose()
        self.temp.cleanup()
        self.key_patch.stop()

    async def test_start_route_persists_exactly_one_credit(self):
        with patch.object(job_runner, 'run_job', AsyncMock()):
            async with self.Session() as db:
                result = await start_google_places(GooglePlacesRequest(query='Handwerk', location='Berlin'), db, self.ctx)
                self.assertEqual(result.status, 'pending')
            await asyncio.sleep(0)
        async with self.Session() as db:
            self.assertEqual((await db.get(Tenant, self.tid)).discover_used, 1)
            self.assertEqual((await db.execute(select(func.count(ScrapeJob.id)))).scalar(), 1)

    async def test_scheduled_and_home_agent_entrypoint_reserves_credit(self):
        async with self.Session() as db:
            await job_runner.create_and_run_job(db, JobType.GOOGLE_PLACES, {'query': 'Handwerk'}, self.tid,
                scheduled_start_at=datetime.utcnow() + timedelta(days=1))
        async with self.Session() as db:
            self.assertEqual((await db.get(Tenant, self.tid)).discover_used, 1)

    async def test_exhausted_and_inactive_plan_cannot_create_job(self):
        for mode in ('exhausted', 'inactive'):
            async with self.Session() as db:
                tenant = await db.get(Tenant, self.tid)
                tenant.billing_active = mode != 'inactive'
                tenant.discover_used = 22 if mode == 'exhausted' else 0
                await db.commit()
                with self.assertRaises(AppError):
                    await job_runner.create_and_run_job(db, JobType.GOOGLE_PLACES, {'query': 'Handwerk'}, self.tid)
            async with self.Session() as db:
                self.assertEqual((await db.execute(select(func.count(ScrapeJob.id)))).scalar(), 0)

    async def test_restart_checks_quota_without_destroying_pending_job(self):
        async with self.Session() as db:
            tenant = await db.get(Tenant, self.tid)
            tenant.billing_active = False
            job = ScrapeJob(tenant_id=self.tid, job_type=JobType.GOOGLE_PLACES, status=JobStatus.PENDING, config={})
            db.add(job)
            await db.commit()
            jid = job.id
            with self.assertRaises(AppError):
                await restart_job(jid, False, db, self.ctx)
        async with self.Session() as db:
            self.assertEqual((await db.get(ScrapeJob, jid)).status, JobStatus.PENDING)
            self.assertEqual((await db.execute(select(func.count(ScrapeJob.id)))).scalar(), 1)

    async def test_successful_restart_reserves_credit(self):
        async with self.Session() as db:
            job = ScrapeJob(tenant_id=self.tid, job_type=JobType.GOOGLE_PLACES, status=JobStatus.FAILED, config={'query': 'Handwerk'})
            db.add(job)
            await db.commit()
            with patch.object(job_runner, 'run_job', AsyncMock()):
                await restart_job(job.id, False, db, self.ctx)
                await asyncio.sleep(0)
        async with self.Session() as db:
            self.assertEqual((await db.get(Tenant, self.tid)).discover_used, 1)
            self.assertEqual((await db.execute(select(func.count(ScrapeJob.id)))).scalar(), 2)

    async def test_commit_failure_rolls_back_credit(self):
        async with self.Session() as db:
            with patch.object(db, 'commit', AsyncMock(side_effect=RuntimeError('synthetic commit failure'))):
                with self.assertRaises(RuntimeError):
                    await job_runner.create_and_run_job(db, JobType.GOOGLE_PLACES, {'query': 'Handwerk'}, self.tid)
        async with self.Session() as db:
            self.assertEqual((await db.get(Tenant, self.tid)).discover_used, 0)
            self.assertEqual((await db.execute(select(func.count(ScrapeJob.id)))).scalar(), 0)

    async def test_two_workers_claim_same_job_only_once(self):
        async with self.Session() as db:
            job = ScrapeJob(tenant_id=self.tid, job_type=JobType.GOOGLE_PLACES, status=JobStatus.PENDING, config={})
            db.add(job)
            await db.commit()
            jid = job.id
        async def fake_collect(*args):
            await asyncio.sleep(0.02)
            return 0
        with patch.object(job_runner, 'AsyncSessionLocal', self.Session), \
             patch.object(job_runner, '_run_google_places', AsyncMock(side_effect=fake_collect)) as collect:
            await asyncio.gather(job_runner.run_job(jid), job_runner.run_job(jid))
            collect.assert_awaited_once()
        async with self.Session() as db:
            self.assertEqual((await db.get(ScrapeJob, jid)).status, JobStatus.COMPLETED)


if __name__ == '__main__':
    unittest.main()
