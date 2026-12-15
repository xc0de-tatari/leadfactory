"""JWT-User ohne Mandanten-Kontext (Bootstrap, Registrierung)."""

from __future__ import annotations

from typing import Optional

import httpx
from fastapi import Header, HTTPException

from app.core.config import settings
from app.core.exceptions import AppError
from app.services.supabase_admin import SupabaseAuthUser, fetch_auth_user


async def require_bearer_user(
    authorization: Optional[str] = Header(None),
) -> SupabaseAuthUser:
    if not settings.is_jwt_auth:
        raise HTTPException(status_code=400, detail="Nur im JWT-Modus verfügbar")
    if not settings.supabase_anon_key.strip():
        raise HTTPException(
            status_code=503,
            detail="Backend: SUPABASE_ANON_KEY fehlt auf Render (Settings → Environment)",
        )
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Authorization: Bearer erforderlich")
    token = authorization.split(" ", 1)[1].strip()
    try:
        return await fetch_auth_user(token)
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except HTTPException:
        raise
    except httpx.RequestError:
        raise HTTPException(status_code=503, detail="Anmeldung vorübergehend nicht erreichbar") from None
    except Exception:
        raise HTTPException(status_code=401, detail="Ungültiges Supabase-Token") from None
