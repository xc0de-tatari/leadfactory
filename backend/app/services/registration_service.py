"""Self-Service Registrierung: neuer Mandant + Owner-Mitgliedschaft."""

from __future__ import annotations

import re
import unicodedata
import uuid
from typing import List, Optional, Tuple

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models.tenant import Tenant, TenantMember, TenantRole
from app.services.billing_service import init_pending_billing
from app.services.outreach_rules_service import ensure_default_rules
from app.services.supabase_admin import SupabaseAuthUser
from app.services.team_service import list_user_tenants
from app.services.workspace_settings_service import get_or_create_settings


def slugify_workspace(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return (s[:48] or "workspace").strip("-")


async def _unique_slug(db: AsyncSession, base: str) -> str:
    candidate = base
    n = 0
    while True:
        exists = await db.execute(select(Tenant.id).where(Tenant.slug == candidate).limit(1))
        if not exists.scalar_one_or_none():
            return candidate
        n += 1
        suffix = f"-{n}"
        candidate = f"{base[: max(1, 48 - len(suffix))]}{suffix}"


async def register_workspace(
    db: AsyncSession,
    auth_user: SupabaseAuthUser,
    *,
    company_name: str,
    display_name: Optional[str] = None,
) -> Tuple[Tenant, TenantMember]:
    company = company_name.strip()
    if len(company) < 2:
        raise AppError("Firmenname zu kurz", code="invalid_company", status_code=400)

    # Serialize concurrent bootstrap/register requests for the same identity.
    # Transaction-scoped locks release on commit/rollback, also after a crash.
    if db.get_bind().dialect.name == "postgresql":
        await db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
            {"key": f"leadfactory-register-user:{auth_user.id}"},
        )

    existing = await list_user_tenants(db, auth_user.id)
    if existing:
        tenant, _role = existing[0]
        raise AppError(
            "Du hast bereits einen Workspace",
            code="workspace_exists",
            status_code=409,
            details={"tenant_slug": tenant.slug},
        )

    base_slug = slugify_workspace(company)
    if db.get_bind().dialect.name == "postgresql":
        await db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
            {"key": f"leadfactory-register-slug:{base_slug}"},
        )
    slug = await _unique_slug(db, base_slug)

    tenant = Tenant(slug=slug, name=company)
    init_pending_billing(tenant)
    db.add(tenant)
    await db.flush()

    owner_name = (display_name or auth_user.display_name or "").strip() or None
    member = TenantMember(
        tenant_id=tenant.id,
        user_id=auth_user.id,
        role=TenantRole.OWNER,
        email=auth_user.email,
        display_name=owner_name,
    )
    db.add(member)
    await db.flush()

    ws = await get_or_create_settings(db, tenant.id, company)
    if owner_name:
        ws.owner_display_name = owner_name
    ws.company_name = company

    await ensure_default_rules(db, tenant.id)
    await db.flush()
    return tenant, member


async def resolve_bootstrap(
    db: AsyncSession,
    auth_user: SupabaseAuthUser,
    *,
    preferred_slug: Optional[str] = None,
) -> dict:
    memberships = await list_user_tenants(db, auth_user.id)
    if not memberships:
        return {
            "needs_registration": True,
            "tenant": None,
            "tenants": [],
        }

    tenants_info = [
        {"slug": t.slug, "name": t.name, "role": r.value}
        for t, r in memberships
    ]

    current: Optional[Tuple[Tenant, TenantRole]] = None
    if preferred_slug:
        for t, r in memberships:
            if t.slug == preferred_slug:
                current = (t, r)
                break
    if not current:
        current = memberships[0]

    tenant, role = current
    return {
        "needs_registration": False,
        "tenant": {
            "slug": tenant.slug,
            "name": tenant.name,
            "role": role.value,
        },
        "tenants": tenants_info,
    }
