"""Offline HTTP privacy and readiness regression coverage."""
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
from fastapi import FastAPI
from app.middleware.enterprise import EnterpriseMiddleware


class HttpPrivacyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.app = FastAPI()
        self.app.add_middleware(EnterpriseMiddleware)

        @self.app.get('/api/auth/me')
        async def profile():
            return {'email': 'buyer@example.test'}

        @self.app.get('/api/shop/orders/{token}/status')
        async def order(token: str):
            return {'status': 'ready'}

        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url='https://example.test')

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_account_and_error_responses_cannot_be_cached(self):
        for path in ('/api/auth/me', '/api/missing'):
            response = await self.client.get(path)
            self.assertEqual(response.headers['cache-control'], 'private, no-store')
            self.assertEqual(response.headers['referrer-policy'], 'no-referrer')
            self.assertEqual(response.headers['x-content-type-options'], 'nosniff')

    async def test_request_ids_are_bounded_and_safe(self):
        for supplied in ('x' * 1000, 'fake\nlog-entry', 'contains spaces'):
            response = await self.client.get('/api/auth/me', headers={'X-Request-Id': supplied})
            actual = response.headers['x-request-id']
            self.assertNotEqual(actual, supplied)
            self.assertRegex(actual, r'^[A-Za-z0-9._-]{1,64}$')
        response = await self.client.get('/api/auth/me', headers={'X-Request-Id': 'trace-123_ABC'})
        self.assertEqual(response.headers['x-request-id'], 'trace-123_ABC')

    async def test_order_token_and_query_are_not_in_application_access_log(self):
        with patch('app.middleware.enterprise.log.info') as log:
            await self.client.get('/api/shop/orders/SECRET/status?token=ALSOSECRET')
        recorded = repr(log.call_args_list)
        self.assertNotIn('SECRET', recorded)
        self.assertIn('[order-token]', recorded)


class ReadinessTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from app.main import app
        self.app = app
        self.previous_status = app.state.startup_status
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='https://example.test')

    async def asyncTearDown(self):
        self.app.state.startup_status = self.previous_status
        await self.client.aclose()

    async def probe(self, startup='ready', db_error=None):
        self.app.state.startup_status = startup
        connection = AsyncMock()
        connection.execute.side_effect = db_error
        engine = MagicMock()
        engine.connect.return_value.__aenter__ = AsyncMock(return_value=connection)
        engine.connect.return_value.__aexit__ = AsyncMock(return_value=False)
        with patch('app.core.database.engine', engine):
            return await self.client.get('/api/health')

    async def test_ready_database_returns_200(self):
        response = await self.probe()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'ok')

    async def test_db_outage_returns_503_without_exception_details(self):
        response = await self.probe(db_error=RuntimeError('sensitive connection string'))
        self.assertEqual(response.status_code, 503)
        self.assertFalse(response.json()['database_connected'])
        self.assertNotIn('sensitive', response.text)

    async def test_not_started_or_failed_startup_is_never_ready(self):
        for state in ('starting', 'failed', 'stopping'):
            response = await self.probe(startup=state)
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()['startup_status'], state)

    async def test_db_timeout_returns_503(self):
        response = await self.probe(db_error=TimeoutError())
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['database_error'], 'TimeoutError')
