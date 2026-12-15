"""Public-only enrichment fetches with DNS validation on every redirect.

Private-network egress must also be denied in deployment: validation and the
HTTP client's connection resolution are separate, so DNS rebinding remains a
network-level concern. Browser fetching is disabled until similarly isolated.
"""
from __future__ import annotations

import asyncio
import ipaddress
import socket
from urllib.parse import urljoin, urlsplit

import httpx

MAX_PAGE_BYTES = 2 * 1024 * 1024
MAX_REDIRECTS = 5


class UnsafeWebTarget(ValueError):
    pass


async def _resolve(host: str, port: int):
    return await asyncio.wait_for(
        asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM), timeout=5)


def _public_ip(value: str) -> bool:
    try:
        address = ipaddress.ip_address(value)
        if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
            address = address.ipv4_mapped
        return address.is_global and not address.is_multicast
    except ValueError:
        return False


async def validate_public_url(url: str) -> None:
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower().rstrip(".")
        port = parts.port or (443 if parts.scheme == "https" else 80)
        if (parts.scheme not in {"http", "https"} or not host
                or parts.username is not None or parts.password is not None
                or port not in {80, 443} or "\\" in url or "%" in host
                or any(ord(c) < 32 for c in url)
                or host == "localhost" or host.endswith((".localhost", ".local", ".internal"))):
            raise UnsafeWebTarget("Nur öffentliche HTTP(S)-Websites sind zulässig")
        try:
            ipaddress.ip_address(host)
        except ValueError:
            addresses = await _resolve(host, port)
            if not addresses or any(not _public_ip(item[4][0]) for item in addresses):
                raise UnsafeWebTarget("Website verweist auf ein nicht öffentliches Netzwerk")
        else:
            if not _public_ip(host):
                raise UnsafeWebTarget("Nicht öffentliche IP-Adresse ist gesperrt")
    except (OSError, asyncio.TimeoutError, UnicodeError, ValueError) as exc:
        if isinstance(exc, UnsafeWebTarget):
            raise
        raise UnsafeWebTarget("Website-Adresse konnte nicht sicher geprüft werden") from exc


async def fetch_public_html(client: httpx.AsyncClient, url: str, *, headers=None):
    current = url
    for attempt in range(MAX_REDIRECTS + 1):
        await validate_public_url(current)
        async with client.stream("GET", current, follow_redirects=False, timeout=8.0,
                                 headers=headers) as response:
            if response.is_redirect:
                target = response.headers.get("location")
                if not target or attempt == MAX_REDIRECTS:
                    return None, current
                current = urljoin(current, target)
                continue
            content_type = response.headers.get("content-type", "").lower()
            if response.status_code != 200 or not any(t in content_type for t in ("text/html", "application/xhtml")):
                return None, current
            chunks = bytearray()
            async for chunk in response.aiter_bytes():
                chunks.extend(chunk)
                if len(chunks) > MAX_PAGE_BYTES:
                    return None, current
            decoded = httpx.Response(200, headers=response.headers, content=bytes(chunks)).text
            return decoded, current
    return None, current
