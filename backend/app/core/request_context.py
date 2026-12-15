"""Request-Kontext für Audit & Fehler."""

from __future__ import annotations

from typing import Optional

from fastapi import Request
from starlette.requests import Request as StarletteRequest


def get_request_id(request: Optional[Request]) -> Optional[str]:
    if request is None:
        return None
    return getattr(request.state, "request_id", None)


def get_client_ip(request: Optional[Request]) -> Optional[str]:
    if request is None:
        return None
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()[:45]
    if request.client:
        return request.client.host
    return None
