"""Mandanten-Team: Mitglieder verwalten."""

from __future__ import annotations

import uuid
from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError, ForbiddenError, NotFoundError
from app.core.tenant import TenantContext
from app.models.tenant import Tenant, TenantMember, TenantRole
from app.services.supabase_admin import SupabaseAuthUser, find_user_by_email, invite_user_by_email


def _display_name(member: TenantMember, auth_user: Optional[SupabaseAuthUser] = None) -> str:
    if member.display_name:
        return member.display_name
    if auth_user and auth_user.display_name:
        return auth_user.display_name
    if member.email:
        return member.email.split("@")[0]
    short = str(member.user_id).replace("-", "")[:6].upper()
    return f"Team {short}"


async def list_team_members(
    db: AsyncSession,
    tenant: TenantContext,
) -> List[TenantMember]:
    result = await db.execute(
        select(TenantMember)
        .where(TenantMember.tenant_id == tenant.tenant_id)
        .order_by(TenantMember.created_at.asc())
    )
    return list(result.scalars().all())


async def count_owners(db: AsyncSession, tenant_id: uuid.UUID) -> int:
    result = await db.execute(
        select(func.count(TenantMember.id)).where(
            TenantMember.tenant_id == tenant_id,
            TenantMember.role == TenantRole.OWNER,
        )
    )
    return int(result.scalar() or 0)


def _assert_can_manage(actor: TenantContext, target_role: TenantRole, *, assigning_role: Optional[TenantRole] = None):
    from app.core.config import settings

    if not settings.is_jwt_auth:
        return
    if not actor.role:
        raise ForbiddenError("Keine Berechtigung")
    if actor.role == TenantRole.MEMBER:
        raise ForbiddenError("Nur Owner/Admin dürfen das Team verwalten", code="insufficient_role")
    if assigning_role == TenantRole.OWNER and actor.role != TenantRole.OWNER:
        raise ForbiddenError("Nur Owner können Owner-Rolle vergeben", code="insufficient_role")
    if target_role == TenantRole.OWNER and actor.role != TenantRole.OWNER:
        raise ForbiddenError("Nur Owner können Owner bearbeiten", code="insufficient_role")


async def _lock_workspace(db: AsyncSession, tenant_id: uuid.UUID) -> Tenant:
    # Serialize membership changes, seat checks and last-owner checks in PostgreSQL.
    result = await db.execute(select(Tenant).where(Tenant.id == tenant_id).with_for_update())
    workspace = result.scalar_one_or_none()
    if workspace is None:
        raise NotFoundError("Workspace nicht gefunden")
    return workspace


async def invite_member(
    db: AsyncSession,
    tenant: TenantContext,
    *,
    email: str,
    role: str,
    display_name: Optional[str] = None,
    send_invite: bool = True,
) -> tuple[TenantMember, bool]:
    from app.core.config import settings

    if not settings.is_jwt_auth:
        raise AppError(
            "Team-Einladungen nur im JWT-Modus",
            code="auth_mode_header",
            status_code=400,
        )

    try:
        target_role = TenantRole(role)
    except ValueError:
        raise AppError("Ungültige Rolle", code="invalid_role", status_code=400)

    _assert_can_manage(tenant, target_role, assigning_role=target_role)

    from app.billing.plans import get_plan
    from app.services.billing_service import assert_billing_active

    workspace = await _lock_workspace(db, tenant.tenant_id)
    assert_billing_active(workspace)
    plan = get_plan(workspace.plan_slug)
    count = await db.execute(
        select(func.count(TenantMember.id)).where(TenantMember.tenant_id == tenant.tenant_id)
    )
    if int(count.scalar() or 0) >= plan.max_users:
        raise AppError(
            "Alle Teamplätze belegt. Bitte einen größeren Plan wählen.",
            code="plan_user_limit", status_code=402,
            details={"max_users": plan.max_users, "plan_slug": workspace.plan_slug},
        )
    duplicate = await db.execute(select(TenantMember).where(
        TenantMember.tenant_id == tenant.tenant_id,
        func.lower(TenantMember.email) == email.strip().lower(),
    ))
    if duplicate.scalar_one_or_none():
        raise AppError("Nutzer ist bereits im Team", code="member_exists", status_code=409)

    auth_user: SupabaseAuthUser
    invited = False
    if send_invite:
        auth_user = await invite_user_by_email(email)
        invited = True
    else:
        found = await find_user_by_email(email)
        if not found:
            raise NotFoundError(
                f"Kein Supabase-User mit {email}. Einladung senden oder User registrieren lassen.",
                code="user_not_found",
            )
        auth_user = found

    existing = await db.execute(
        select(TenantMember).where(
            TenantMember.tenant_id == tenant.tenant_id,
            TenantMember.user_id == auth_user.id,
        )
    )
    if existing.scalar_one_or_none():
        raise AppError("Nutzer ist bereits im Team", code="member_exists", status_code=409)

    member = TenantMember(
        tenant_id=tenant.tenant_id,
        user_id=auth_user.id,
        role=target_role,
        email=auth_user.email or email.strip().lower(),
        display_name=display_name or auth_user.display_name,
    )
    db.add(member)
    await db.flush()
    return member, invited


async def update_member(
    db: AsyncSession,
    tenant: TenantContext,
    member_id: uuid.UUID,
    *,
    role: Optional[str] = None,
    display_name: Optional[str] = None,
) -> TenantMember:
    await _lock_workspace(db, tenant.tenant_id)
    member = await db.get(TenantMember, member_id)
    if not member or member.tenant_id != tenant.tenant_id:
        raise NotFoundError("Teammitglied nicht gefunden")

    _assert_can_manage(tenant, member.role)
    new_role = member.role
    if role is not None:
        try:
            new_role = TenantRole(role)
        except ValueError:
            raise AppError("Ungültige Rolle", code="invalid_role", status_code=400)
        _assert_can_manage(tenant, member.role, assigning_role=new_role)
        if member.role == TenantRole.OWNER and new_role != TenantRole.OWNER:
            owners = await count_owners(db, tenant.tenant_id)
            if owners <= 1:
                raise AppError(
                    "Letzter Owner kann nicht herabgestuft werden",
                    code="last_owner",
                    status_code=400,
                )
        member.role = new_role

    if display_name is not None:
        member.display_name = display_name.strip() or None

    await db.flush()
    return member


async def remove_member(
    db: AsyncSession,
    tenant: TenantContext,
    member_id: uuid.UUID,
) -> None:
    await _lock_workspace(db, tenant.tenant_id)
    member = await db.get(TenantMember, member_id)
    if not member or member.tenant_id != tenant.tenant_id:
        raise NotFoundError("Teammitglied nicht gefunden")

    _assert_can_manage(tenant, member.role)

    if tenant.user_id and member.user_id == tenant.user_id:
        raise AppError("Eigenes Konto kann nicht entfernt werden", code="cannot_remove_self", status_code=400)

    if member.role == TenantRole.OWNER:
        owners = await count_owners(db, tenant.tenant_id)
        if owners <= 1:
            raise AppError(
                "Letzter Owner kann nicht entfernt werden",
                code="last_owner",
                status_code=400,
            )

    await db.delete(member)
    await db.flush()


async def list_user_tenants(db: AsyncSession, user_id: uuid.UUID) -> List[tuple[Tenant, TenantRole]]:
    result = await db.execute(
        select(Tenant, TenantMember.role)
        .join(TenantMember, TenantMember.tenant_id == Tenant.id)
        .where(TenantMember.user_id == user_id)
        .order_by(Tenant.name.asc())
    )
    return [(row[0], row[1]) for row in result.all()]
