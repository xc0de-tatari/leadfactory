"""Strict geocoding distinguishes an unknown city from Google setup/outages."""
import unittest
from unittest.mock import AsyncMock, patch
import httpx
from app.core.config import settings
from app.core.exceptions import AppError
from app.scrapers import geocoding


class GeocodingErrorsTests(unittest.IsolatedAsyncioTestCase):
    async def call(self, payload=None, status=200, error=None, legacy=False):
        client = AsyncMock()
        if error:
            client.get.side_effect = error
        else:
            client.get.return_value = httpx.Response(status, json=payload)
        with patch.object(settings, 'google_places_api_key', 'synthetic-secret'), \
             patch.object(geocoding, '_geocode_cache', {}), \
             patch.object(geocoding.httpx, 'AsyncClient') as factory:
            factory.return_value.__aenter__.return_value = client
            function = geocoding.geocode_location if legacy else geocoding.geocode_location_required
            result = await function('München')
            self.assertEqual(client.get.call_args.kwargs['params']['address'], 'München, Deutschland')
            return result

    async def test_munich_success_returns_coordinates(self):
        result = await self.call({'status': 'OK', 'results': [{'geometry': {'location': {'lat': 48.137154, 'lng': 11.576124}}}]})
        self.assertEqual(result, (48.137154, 11.576124))

    async def test_billing_and_permission_errors_do_not_blame_munich(self):
        for http_status in (200, 403):
            with self.subTest(http_status=http_status), self.assertRaises(AppError) as error:
                await self.call({'status': 'REQUEST_DENIED', 'error_message': 'You must enable Billing; key=synthetic-secret'}, status=http_status)
            self.assertEqual(error.exception.code, 'geocoding_not_authorized')
            self.assertEqual(error.exception.status_code, 503)
            self.assertIn('Abrechnung', error.exception.message)
            self.assertNotIn('Postleitzahl', error.exception.message)
            self.assertNotIn('synthetic-secret', error.exception.message)

    async def test_zero_results_and_invalid_location_are_distinct(self):
        for provider_status, expected in [('ZERO_RESULTS', 'geocoding_not_found'), ('INVALID_REQUEST', 'geocoding_invalid_location')]:
            with self.assertRaises(AppError) as error:
                await self.call({'status': provider_status, 'results': []})
            self.assertEqual(error.exception.code, expected)
            self.assertEqual(error.exception.status_code, 422)
            self.assertIn('Postleitzahl', error.exception.message)

    async def test_quota_status_in_body_and_http_429(self):
        for status, body in [(200, {'status': 'OVER_QUERY_LIMIT'}), (429, {})]:
            with self.assertRaises(AppError) as error:
                await self.call(body, status=status)
            self.assertEqual(error.exception.code, 'geocoding_quota_exceeded')
            self.assertEqual(error.exception.status_code, 503)

    async def test_transport_timeout_and_server_failure(self):
        with self.assertRaises(AppError) as error:
            await self.call(error=httpx.ReadTimeout(''))
        self.assertEqual(error.exception.code, 'geocoding_timeout')
        with self.assertRaises(AppError) as error:
            await self.call({}, status=503)
        self.assertEqual(error.exception.code, 'geocoding_unavailable')

    async def test_legacy_keeps_optional_none_contract(self):
        self.assertIsNone(await self.call({'status': 'REQUEST_DENIED'}, legacy=True))
        self.assertIsNone(await self.call({'status': 'ZERO_RESULTS'}, legacy=True))
        self.assertIsNone(await self.call(error=httpx.ConnectError('offline'), legacy=True))

    async def test_live_billing_denial_refunds_discover_credit(self):
        from datetime import datetime, timedelta
        from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
        from app.core.database import Base
        from app.models.job import ScrapeJob, JobType, JobStatus
        from app.models.tenant import Tenant
        from app.services import discover_service, job_runner
        from app.services.billing_service import activate_tenant_plan

        engine = create_async_engine('sqlite+aiosqlite:///:memory:')
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        Session = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with Session() as db:
                tenant = Tenant(slug='munich-billing-qa', name='QA')
                activate_tenant_plan(tenant, 'growth')
                db.add(tenant)
                await db.commit()
                tid = tenant.id
            client = AsyncMock()
            client.get.return_value = httpx.Response(200, json={
                'status': 'REQUEST_DENIED', 'results': [],
                'error_message': 'You must enable Billing on the Google Cloud Project',
            })
            with patch.object(settings, 'google_places_api_key', 'synthetic-secret'), \
                 patch.object(geocoding, '_geocode_cache', {}), \
                 patch.object(geocoding.httpx, 'AsyncClient') as factory, \
                 patch.object(job_runner, 'AsyncSessionLocal', Session), \
                 patch.object(discover_service, 'AsyncSessionLocal', Session), \
                 patch.object(discover_service, 'fetch_discover_page', AsyncMock()) as places:
                factory.return_value.__aenter__.return_value = client
                async with Session() as db:
                    job = await job_runner.create_and_run_job(db, JobType.GOOGLE_PLACES,
                        {'query': 'Spedition', 'location': 'München', 'radius_km': 50}, tid,
                        scheduled_start_at=datetime.utcnow() + timedelta(days=1))
                    jid = job.id
                await job_runner.run_job(jid)
                places.assert_not_awaited()
            async with Session() as db:
                job = await db.get(ScrapeJob, jid)
                tenant = await db.get(Tenant, tid)
                self.assertEqual(job.status, JobStatus.FAILED)
                self.assertEqual(job.config['error_code'], 'geocoding_not_authorized')
                self.assertIn('Abrechnung', job.error_message)
                self.assertNotIn('Postleitzahl', job.error_message)
                self.assertTrue(job.config['discover_credit']['refunded'])
                self.assertEqual(tenant.discover_used, 0)
        finally:
            await engine.dispose()
