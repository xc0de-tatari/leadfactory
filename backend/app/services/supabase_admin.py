"""Supabase Auth Admin (Einladungen, User-Lookup) — benötigt SUPABASE_SERVICE_ROLE_KEY."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any, Optional

import httpx

from app.core.config import settings
from app.core.exceptions import AppError


@dataclass(frozen=True)
class SupabaseAuthUser:
    id: uuid.UUID
    email: Optional[str]
    display_name: Optional[str]
    email_confirmed: bool = False


def _admin_headers() -> dict[str, str]:
    if not settings.supabase_service_role_key:
        raise AppError(
            "Supabase Service Role Key fehlt — Einladungen nicht möglich",
            code="supabase_admin_not_configured",
            status_code=503,
        )
    return {
        "apikey": settings.supabase_service_role_key,
        "Authorization": f"Bearer {settings.supabase_service_role_key}",
        "Content-Type": "application/json",
    }


def _base() -> str:
    return f"{settings.supabase_url.rstrip('/')}/auth/v1"


async def fetch_auth_user(token: str) -> SupabaseAuthUser:
    """Aktuellen User per Access-Token (anon key)."""
    if not settings.supabase_anon_key:
        raise AppError("Supabase nicht konfiguriert", code="supabase_not_configured", status_code=503)
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            r = await client.get(
                f"{_base()}/user",
                headers={
                    "apikey": settings.supabase_anon_key,
                    "Authorization": f"Bearer {token}",
                },
            )
    except httpx.RequestError as exc:
        raise AppError("Anmeldung vorübergehend nicht erreichbar", code="auth_unavailable", status_code=503) from exc
    if r.status_code == 429 or r.status_code >= 500:
        raise AppError("Anmeldung vorübergehend nicht verfügbar", code="auth_unavailable", status_code=503)
    if r.status_code != 200:
        raise AppError("Ungültiges Supabase-Token", code="invalid_token", status_code=401)
    data = r.json()
    meta = data.get("user_metadata") or {}
    name = meta.get("full_name") or meta.get("name") or meta.get("display_name")
    return SupabaseAuthUser(
        id=uuid.UUID(data["id"]),
        email=data.get("email"),
        display_name=name,
        email_confirmed=bool(data.get("email_confirmed_at")),
    )


async def find_user_by_email(email: str) -> Optional[SupabaseAuthUser]:
    """User in Supabase Auth suchen (Admin API)."""
    normalized = email.strip().lower()
    async with httpx.AsyncClient(timeout=15.0) as client:
        page = 1
        while page <= 5:
            r = await client.get(
                f"{_base()}/admin/users",
                params={"page": page, "per_page": 200},
                headers=_admin_headers(),
            )
            if r.status_code != 200:
                raise AppError(
                    "Supabase User-Suche fehlgeschlagen",
                    code="supabase_admin_error",
                    status_code=502,
                )
            payload = r.json()
            users = payload.get("users") if isinstance(payload, dict) else payload
            if not isinstance(users, list):
                break
            for u in users:
                em = (u.get("email") or "").lower()
                if em == normalized:
                    return _parse_admin_user(u)
            if len(users) < 200:
                break
            page += 1
    return None


async def invite_user_by_email(email: str) -> SupabaseAuthUser:
    """Einladung per E-Mail (neuer oder bestehender User)."""
    existing = await find_user_by_email(email)
    if existing:
        return existing
    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.post(
            f"{_base()}/invite",
            json={"email": email.strip().lower()},
            headers=_admin_headers(),
        )
    if r.status_code not in (200, 201):
        detail = r.text[:300]
        raise AppError(
            f"Einladung fehlgeschlagen: {detail}",
            code="invite_failed",
            status_code=502,
        )
    return _parse_admin_user(r.json())


def _parse_admin_user(data: dict[str, Any]) -> SupabaseAuthUser:
    meta = data.get("user_metadata") or {}
    name = meta.get("full_name") or meta.get("name") or meta.get("display_name")
    return SupabaseAuthUser(
        id=uuid.UUID(data["id"]),
        email=data.get("email"),
        display_name=name,
        email_confirmed=bool(data.get("email_confirmed_at")),
    )
