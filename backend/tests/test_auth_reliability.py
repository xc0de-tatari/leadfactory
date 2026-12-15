"""Auth provider outages must not be reported as invalid credentials."""
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from app.core.exceptions import AppError
from app.services.supabase_admin import fetch_auth_user


class AuthReliabilityTests(unittest.IsolatedAsyncioTestCase):
    async def _fetch(self, status=None, error=None):
        client = AsyncMock()
        if error:
            client.get.side_effect = error
        else:
            client.get.return_value = httpx.Response(status)
        with patch("app.services.supabase_admin.settings") as settings, patch(
            "app.services.supabase_admin.httpx.AsyncClient"
        ) as factory:
            settings.supabase_anon_key = "test-public-key"
            settings.supabase_url = "https://auth.example.test"
            factory.return_value.__aenter__.return_value = client
            with self.assertRaises(AppError) as raised:
                await fetch_auth_user("test-token")
            return raised.exception

    async def test_provider_outages_remain_retryable(self):
        for status in (429, 500, 502, 503):
            with self.subTest(status=status):
                error = await self._fetch(status)
                self.assertEqual(error.status_code, 503)
                self.assertEqual(error.code, "auth_unavailable")

    async def test_network_timeout_remains_retryable(self):
        error = await self._fetch(error=httpx.ConnectTimeout("network unavailable"))
        self.assertEqual(error.status_code, 503)

    async def test_invalid_credentials_still_rejected(self):
        error = await self._fetch(401)
        self.assertEqual(error.status_code, 401)
        self.assertEqual(error.code, "invalid_token")


class TenantAuthOutageTests(unittest.IsolatedAsyncioTestCase):
    async def test_tenant_dependency_preserves_auth_outage_status(self):
        from fastapi import HTTPException
        from app.core.tenant import _verify_supabase_user
        with patch('app.services.supabase_admin.fetch_auth_user',
                   new=AsyncMock(side_effect=AppError('Retry later', status_code=503))):
            with self.assertRaises(HTTPException) as raised:
                await _verify_supabase_user('test-token')
            self.assertEqual(raised.exception.status_code, 503)
