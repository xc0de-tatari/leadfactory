"""Mandanten-Kontext für Multi-Tenant-SaaS (Header oder Supabase JWT)."""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.models.tenant import Tenant, TenantMember, TenantRole


@dataclass(frozen=True)
class TenantContext:
    tenant_id: uuid.UUID
    slug: str
    name: str
    user_id: Optional[uuid.UUID] = None
    role: Optional[TenantRole] = None


async def _load_tenant_by_slug(db: AsyncSession, slug: str) -> Tenant:
    result = await db.execute(select(Tenant).where(Tenant.slug == slug))
    tenant = result.scalar_one_or_none()
    if not tenant:
        raise HTTPException(status_code=404, detail=f"Mandant '{slug}' nicht gefunden")
    return tenant


async def _verify_supabase_user(token: str) -> uuid.UUID:
    from app.core.exceptions import AppError
    from app.services.supabase_admin import fetch_auth_user

    try:
        return (await fetch_auth_user(token)).id
    except AppError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc



async def get_tenant_context(
    db: AsyncSession = Depends(get_db),
    x_tenant_slug: Optional[str] = Header(None, alias=settings.tenant_header),
    authorization: Optional[str] = Header(None),
) -> TenantContext:
    """
    Auflösung:
    - header: X-Tenant-Slug (oder default_tenant_slug)
    - jwt: Bearer-Token + Mitgliedschaft in tenant_members
    """
    user_id: Optional[uuid.UUID] = None
    role: Optional[TenantRole] = None

    if settings.is_jwt_auth:
        if not authorization or not authorization.lower().startswith("bearer "):
            raise HTTPException(status_code=401, detail="Authorization: Bearer erforderlich")
        user_id = await _verify_supabase_user(authorization.split(" ", 1)[1].strip())
        from app.services.team_service import list_user_tenants

        memberships = await list_user_tenants(db, user_id)
        if x_tenant_slug is not None:
            selected = next(((t, r) for t, r in memberships if t.slug == x_tenant_slug), None)
            if selected is None:
                raise HTTPException(status_code=403, detail="Kein Zugriff auf diesen Workspace")
            tenant, role = selected
        else:
            if not memberships:
                raise HTTPException(status_code=403, detail="Kein Workspace — bitte registrieren")
            tenant, role = next(
                ((t, r) for t, r in memberships if t.slug == settings.default_tenant_slug),
                memberships[0],
            )
        return TenantContext(
            tenant_id=tenant.id, slug=tenant.slug, name=tenant.name, user_id=user_id, role=role
        )

    slug = x_tenant_slug or settings.default_tenant_slug
    if not slug:
        raise HTTPException(
            status_code=400,
            detail=f"Header '{settings.tenant_header}' oder DEFAULT_TENANT_SLUG setzen",
        )
    tenant = await _load_tenant_by_slug(db, slug)
    return TenantContext(tenant_id=tenant.id, slug=tenant.slug, name=tenant.name)


async def require_lead(db: AsyncSession, lead_id: int, tenant_id: uuid.UUID) -> "Lead":
    from app.models.lead import Lead

    lead = await db.get(Lead, lead_id)
    if not lead or lead.tenant_id != tenant_id:
        raise HTTPException(status_code=404, detail="Lead nicht gefunden")
    return lead


async def require_job(db: AsyncSession, job_id: int, tenant_id: uuid.UUID) -> "ScrapeJob":
    from app.models.job import ScrapeJob

    job = await db.get(ScrapeJob, job_id)
    if not job or job.tenant_id != tenant_id:
        raise HTTPException(status_code=404, detail="Job nicht gefunden")
    return job
