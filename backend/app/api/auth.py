"""Enterprise Auth — Session-Info, Registrierung & Konfiguration."""

import asyncio
import logging
from typing import Optional

log = logging.getLogger("leadfactory.auth")

from fastapi import APIRouter, Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth_user import require_bearer_user
from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import AppError
from app.core.tenant import TenantContext, get_tenant_context
from app.schemas.auth_team import (
    AuthBootstrapResponse,
    AuthConfigResponse,
    AuthMeResponse,
    AuthRegisterRequest,
    AuthRegisterResponse,
    TenantMembershipInfo,
)
from app.services.registration_service import register_workspace, resolve_bootstrap
from app.services.supabase_admin import SupabaseAuthUser
from app.services.team_service import list_user_tenants

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/config", response_model=AuthConfigResponse)
async def auth_config():
    """Öffentliche Auth-Konfiguration für das Frontend."""
    # Key nie im JSON — nur ob Backend ihn hat (Render-Env SUPABASE_ANON_KEY)
    anon_configured = bool(settings.is_jwt_auth and settings.supabase_anon_key.strip())
    return AuthConfigResponse(
        auth_mode=settings.effective_tenant_auth_mode,
        supabase_url=settings.supabase_url if settings.is_jwt_auth else None,
        supabase_anon_key="configured" if anon_configured else None,
    )


@router.get("/me", response_model=AuthMeResponse)
async def auth_me(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
    authorization: Optional[str] = Header(None),
):
    email = None
    user_id = str(tenant.user_id) if tenant.user_id else None

    if settings.is_jwt_auth and authorization and authorization.lower().startswith("bearer "):
        from app.services.supabase_admin import fetch_auth_user

        token = authorization.split(" ", 1)[1].strip()
        auth_user = await fetch_auth_user(token)
        user_id = str(auth_user.id)
        email = auth_user.email
        memberships = await list_user_tenants(db, auth_user.id)
        tenants = [
            TenantMembershipInfo(slug=t.slug, name=t.name, role=r.value)
            for t, r in memberships
        ]
    else:
        tenants = [
            TenantMembershipInfo(
                slug=tenant.slug,
                name=tenant.name,
                role=tenant.role.value if tenant.role else "member",
            )
        ]

    current = TenantMembershipInfo(
        slug=tenant.slug,
        name=tenant.name,
        role=tenant.role.value if tenant.role else "member",
    )
    return AuthMeResponse(
        auth_mode=settings.effective_tenant_auth_mode,
        user_id=user_id,
        email=email,
        tenant=current,
        tenants=tenants if tenants else [current],
    )


@router.get("/bootstrap", response_model=AuthBootstrapResponse)
async def auth_bootstrap(
    db: AsyncSession = Depends(get_db),
    auth_user: SupabaseAuthUser = Depends(require_bearer_user),
    x_tenant_slug: Optional[str] = Header(None, alias=settings.tenant_header),
):
    """Nach Login/Sign-up: Workspace-Status ohne bestehende Mitgliedschaft."""
    data = await resolve_bootstrap(db, auth_user, preferred_slug=x_tenant_slug)
    tenant = None
    if data.get("tenant"):
        t = data["tenant"]
        tenant = TenantMembershipInfo(slug=t["slug"], name=t["name"], role=t["role"])
    tenants = [TenantMembershipInfo(**x) for x in data.get("tenants") or []]
    return AuthBootstrapResponse(
        auth_mode=settings.effective_tenant_auth_mode,
        user_id=str(auth_user.id),
        email=auth_user.email,
        needs_registration=data["needs_registration"],
        tenant=tenant,
        tenants=tenants,
    )


@router.post("/register", response_model=AuthRegisterResponse)
async def auth_register(
    body: AuthRegisterRequest,
    db: AsyncSession = Depends(get_db),
    auth_user: SupabaseAuthUser = Depends(require_bearer_user),
):
    """Neuen Mandanten anlegen (Self-Service Sign-up)."""
    try:
        tenant, member = await register_workspace(
            db,
            auth_user,
            company_name=body.company_name,
            display_name=body.display_name,
        )
        await db.commit()
    except AppError:
        await db.rollback()
        raise
    except Exception as exc:
        await db.rollback()
        raise AppError(
            "Registrierung fehlgeschlagen",
            code="register_failed",
            status_code=500,
        ) from exc

    if auth_user.email:
        try:
            from app.services.welcome_email_service import send_welcome_subscriber_email

            asyncio.create_task(
                send_welcome_subscriber_email(
                    to_email=auth_user.email,
                    display_name=body.display_name or auth_user.display_name,
                    company_name=tenant.name,
                )
            )
        except Exception as exc:
            log.warning("Welcome email skipped after register: %s", exc)

    info = TenantMembershipInfo(slug=tenant.slug, name=tenant.name, role=member.role.value)
    return AuthRegisterResponse(
        tenant=info,
        message=f"Workspace „{tenant.name}“ steht bereit — sichere jetzt deinen Plan und schalte die Fabrik frei.",
    )
