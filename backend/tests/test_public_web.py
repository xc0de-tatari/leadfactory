"""Synthetic enrichment traffic only: no DNS or external/internal HTTP calls."""
import socket
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from app.scrapers.impressum import fetch_page, scrape_website
from app.scrapers.playwright_fetch import fetch_page_playwright
from app.scrapers.public_web import MAX_PAGE_BYTES, UnsafeWebTarget, validate_public_url


def dns(*addresses):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, '', (value, 443)) for value in addresses]


class PublicWebTests(unittest.IsolatedAsyncioTestCase):
    async def test_private_targets_never_reach_transport(self):
        calls = []
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda req: calls.append(req))) as client:
            for url in ['http://127.0.0.1', 'http://169.254.169.254/latest/meta-data',
                        'https://10.0.0.1', 'https://192.168.1.1', 'http://[::1]',
                        'http://[::ffff:127.0.0.1]', 'http://localhost.',
                        'file:///etc/passwd', 'ftp://example.org',
                        'https://user:secret@example.org', 'https://example.org:8080',
                        'https://example.org\\@127.0.0.1']:
                with self.subTest(url=url):
                    self.assertIsNone((await fetch_page(client, url))[0])
        self.assertEqual(calls, [])

    async def test_private_or_mixed_dns_answers_fail_closed(self):
        for records in [dns('127.0.0.1'), dns('93.184.216.34', '10.0.0.1'), []]:
            with patch('app.scrapers.public_web._resolve', AsyncMock(return_value=records)):
                with self.assertRaises(UnsafeWebTarget):
                    await validate_public_url('https://customer.example')

    async def test_dns_error_fails_closed(self):
        with patch('app.scrapers.public_web._resolve', AsyncMock(side_effect=socket.gaierror('test'))):
            with self.assertRaises(UnsafeWebTarget):
                await validate_public_url('https://customer.example')

    async def test_public_redirect_to_metadata_is_not_followed(self):
        calls = []
        def handler(request):
            calls.append(str(request.url))
            return httpx.Response(302, headers={'location': 'http://169.254.169.254/latest/meta-data'})
        with patch('app.scrapers.public_web._resolve', AsyncMock(return_value=dns('93.184.216.34'))):
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=True) as client:
                self.assertIsNone((await fetch_page(client, 'https://customer.example'))[0])
        self.assertEqual(calls, ['https://customer.example'])

    async def test_public_redirect_revalidates_target_dns(self):
        calls = []
        def handler(request):
            calls.append(str(request.url))
            return httpx.Response(302, headers={'location': 'https://internal.example/impressum'})
        with patch('app.scrapers.public_web._resolve', AsyncMock(side_effect=[dns('93.184.216.34'), dns('10.0.0.2')])) as resolve:
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
                self.assertIsNone((await fetch_page(client, 'https://customer.example'))[0])
            self.assertEqual(resolve.await_count, 2)
        self.assertEqual(len(calls), 1)

    async def test_public_html_and_relative_redirect_work(self):
        def handler(request):
            if request.url.path == '/':
                return httpx.Response(301, headers={'location': '/impressum'})
            return httpx.Response(200, headers={'content-type': 'text/html; charset=utf-8'},
                                  text='<html>Müller info@customer.example</html>')
        with patch('app.scrapers.public_web._resolve', AsyncMock(return_value=dns('93.184.216.34'))) as resolve:
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
                html, final = await fetch_page(client, 'https://customer.example')
            self.assertIn('Müller', html)
            self.assertEqual(final, 'https://customer.example/impressum')
            self.assertEqual(resolve.await_count, 2)

    async def test_oversized_html_is_rejected(self):
        def handler(request):
            return httpx.Response(200, headers={'content-type': 'text/html'}, content=b'x' * (MAX_PAGE_BYTES + 1))
        with patch('app.scrapers.public_web._resolve', AsyncMock(return_value=dns('93.184.216.34'))):
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
                self.assertIsNone((await fetch_page(client, 'https://customer.example'))[0])

    async def test_google_website_enrichment_blocks_private_target(self):
        calls = []
        with patch('app.scrapers.public_web._resolve', AsyncMock(return_value=dns('127.0.0.1'))):
            async with httpx.AsyncClient(transport=httpx.MockTransport(lambda req: calls.append(req))) as client:
                result = await scrape_website('http://127.0.0.1', client=client)
        self.assertIsNone(result.email)
        self.assertEqual(calls, [])

    async def test_unguarded_browser_fallback_cannot_launch(self):
        for url in ('http://127.0.0.1', 'https://customer.example'):
            self.assertEqual(await fetch_page_playwright(url), (None, url))


if __name__ == '__main__':
    unittest.main()
