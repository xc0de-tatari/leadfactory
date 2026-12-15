"""Google HTTP errors are explicit, sanitized, and never silently partial-success."""
import unittest
from unittest.mock import AsyncMock, patch
import httpx
from app.core.config import settings
from app.core.exceptions import AppError
from app.scrapers.google_places import fetch_discover_page


class DiscoverProviderTests(unittest.IsolatedAsyncioTestCase):
    async def request(self, response=None, error=None, **kwargs):
        client = AsyncMock()
        if error:
            client.post.side_effect = error
        else:
            client.post.return_value = response
        with patch.object(settings, 'google_places_api_key', 'synthetic-private-key'), \
             patch('app.scrapers.google_places.httpx.AsyncClient') as factory:
            factory.return_value.__aenter__.return_value = client
            return await fetch_discover_page('Spedition', 'Frankfurt', **kwargs)

    async def test_403_sanitized_and_actionable(self):
        with self.assertRaises(AppError) as error:
            await self.request(httpx.Response(403, json={'error': {'message': 'The caller does not have permission; key=synthetic-private-key'}}))
        self.assertEqual(error.exception.code, 'places_not_authorized')
        self.assertNotIn('synthetic-private-key', error.exception.message)
        self.assertIn('freigeschaltet', error.exception.message)

    async def test_quota_and_network_errors_not_empty_success(self):
        for code in (429, 503):
            with self.assertRaises(AppError) as error:
                await self.request(httpx.Response(code, json={}))
            self.assertEqual(error.exception.status_code, 503)
        with self.assertRaises(AppError) as error:
            await self.request(error=httpx.ReadTimeout(''))
        self.assertEqual(error.exception.code, 'places_unavailable')
        self.assertTrue(error.exception.message)

    async def test_radius_without_coordinates_fails_before_provider(self):
        with self.assertRaises(AppError) as error:
            await self.request(radius_km=25)
        self.assertEqual(error.exception.code, 'geocoding_failed')

    async def test_valid_empty_page_is_distinct_from_provider_failure(self):
        result = await self.request(httpx.Response(200, json={}))
        self.assertEqual(result.places, [])
        self.assertIsNone(result.next_page_token)
