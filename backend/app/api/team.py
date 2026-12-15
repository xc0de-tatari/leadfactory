"""Enterprise Team-Verwaltung."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rbac import require_admin
from app.core.tenant import TenantContext, get_tenant_context
from app.schemas.auth_team import (
    TeamMemberInviteRequest,
    TeamMemberInviteResponse,
    TeamMemberItem,
    TeamMemberListResponse,
    TeamMemberUpdateRequest,
)
from app.services.audit_service import audit_from_request
from app.services.team_service import (
    _display_name,
    invite_member,
    list_team_members,
    remove_member,
    update_member,
)

router = APIRouter(prefix="/api/team", tags=["team"])


def _to_item(member, tenant: TenantContext) -> TeamMemberItem:
    return TeamMemberItem(
        id=str(member.id),
        user_id=str(member.user_id),
        email=member.email,
        display_name=_display_name(member),
        role=member.role.value,
        created_at=member.created_at,
        is_self=bool(tenant.user_id and member.user_id == tenant.user_id),
    )


@router.get("/members", response_model=TeamMemberListResponse)
async def get_team_members(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    rows = await list_team_members(db, tenant)
    return TeamMemberListResponse(items=[_to_item(m, tenant) for m in rows])


@router.post("/members", response_model=TeamMemberInviteResponse, status_code=201)
async def post_invite_member(
    body: TeamMemberInviteRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(require_admin()),
):
    member, invited = await invite_member(
        db,
        tenant,
        email=body.email,
        role=body.role,
        display_name=body.display_name,
        send_invite=True,
    )
    await audit_from_request(
        db,
        request,
        tenant,
        action="team.member_invite",
        entity_type="tenant_member",
        entity_id=str(member.id),
        summary=f"Team: {body.email} als {body.role} eingeladen",
        meta={"email": body.email, "role": body.role, "invited": invited},
    )
    await db.commit()
    return TeamMemberInviteResponse(member=_to_item(member, tenant), invited=invited)


@router.patch("/members/{member_id}", response_model=TeamMemberItem)
async def patch_team_member(
    member_id: uuid.UUID,
    body: TeamMemberUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(require_admin()),
):
    member = await update_member(
        db,
        tenant,
        member_id,
        role=body.role,
        display_name=body.display_name,
    )
    await audit_from_request(
        db,
        request,
        tenant,
        action="team.member_update",
        entity_type="tenant_member",
        entity_id=str(member.id),
        summary=f"Teammitglied aktualisiert ({member.role.value})",
        meta={"role": body.role, "display_name": body.display_name},
    )
    await db.commit()
    return _to_item(member, tenant)


@router.delete("/members/{member_id}", status_code=204)
async def delete_team_member(
    member_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(require_admin()),
):
    rows = await list_team_members(db, tenant)
    target = next((m for m in rows if m.id == member_id), None)
    label = target.email if target else str(member_id)
    await remove_member(db, tenant, member_id)
    await audit_from_request(
        db,
        request,
        tenant,
        action="team.member_remove",
        entity_type="tenant_member",
        entity_id=str(member_id),
        summary=f"Teammitglied entfernt: {label}",
    )
    await db.commit()
