"""Browser enrichment is disabled until an isolated egress boundary is available.

Checking only page.goto is insufficient: pages can request arbitrary internal
resources through redirects, frames, fetch, WebSockets and service workers.
HTTP enrichment remains available through public_web's guarded fetcher.
"""
from typing import Optional, Tuple


async def fetch_page_playwright(url: str) -> Tuple[Optional[str], str]:
    return None, url


async def shutdown_browser() -> None:
    pass
