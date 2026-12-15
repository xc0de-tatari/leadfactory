"""Request-ID, Timing, strukturiertes Logging."""

from __future__ import annotations

import logging
import re
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

log = logging.getLogger("leadfactory.http")


class EnterpriseMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        supplied_id = request.headers.get("X-Request-Id", "")
        request_id = supplied_id if re.fullmatch(r"[A-Za-z0-9._-]{1,64}", supplied_id) else str(uuid.uuid4())[:12]
        request.state.request_id = request_id
        t0 = time.perf_counter()
        path = request.url.path
        private_order = path.startswith("/api/shop/orders/")
        if private_order:
            parts = path.split('/')
            if len(parts) > 4:
                parts[4] = "[order-token]"
            path = '/'.join(parts)
        try:
            response = await call_next(request)
        except Exception:
            log.exception(
                "unhandled request_id=%s %s %s",
                request_id,
                request.method,
                path,
            )
            raise
        elapsed_ms = (time.perf_counter() - t0) * 1000
        response.headers["X-Request-Id"] = request_id
        if request.url.path.startswith("/api/"):
            # Includes errors and header-auth development workspaces: never cache
            # account, CRM, billing or token-bearing responses in shared proxies.
            response.headers["Cache-Control"] = "private, no-store"
            response.headers["Referrer-Policy"] = "no-referrer"
            response.headers["X-Content-Type-Options"] = "nosniff"
        if request.url.path.startswith("/api/"):
            log.info(
                "%s %s %s %.0fms",
                request.method,
                path,
                response.status_code,
                elapsed_ms,
            )
        return response
