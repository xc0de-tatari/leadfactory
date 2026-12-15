"""API: Lead-Gruppen (Ordner)."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError

from app.api.lead_helpers import lead_to_response
from app.core.database import get_db
from app.core.rbac import require_admin
from app.core.tenant import TenantContext, get_tenant_context
from app.schemas.lead import LeadListResponse
from app.schemas.lead_group import (
    LeadGroupCreate,
    LeadGroupDeleteResponse,
    LeadGroupDetailResponse,
    LeadGroupMembersUpdate,
    LeadGroupResponse,
    LeadGroupStats,
    LeadGroupUpdate,
)
from app.services.lead_group_service import (
    add_all_from_saved_filter,
    add_members,
    create_group,
    ensure_group_name_available,
    handle_group_integrity_error,
    delete_group,
    get_group,
    list_group_leads,
    list_groups,
    member_lead_ids,
    remove_members,
    _stats_for_group,
)

router = APIRouter(prefix="/api/lead-groups", tags=["lead-groups"])


def _to_response(group, stats: dict) -> LeadGroupResponse:
    return LeadGroupResponse(
        id=group.id,
        name=group.name,
        saved_filter=group.saved_filter or {},
        stats=LeadGroupStats(**stats),
        created_at=group.created_at,
        updated_at=group.updated_at,
    )


@router.get("", response_model=List[LeadGroupResponse])
async def get_lead_groups(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    rows = await list_groups(db, tenant.tenant_id)
    return [_to_response(g, s) for g, s in rows]


@router.post("", response_model=LeadGroupDetailResponse, status_code=201)
async def post_lead_group(
    data: LeadGroupCreate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        group = await create_group(
            db,
            tenant.tenant_id,
            name=data.name,
            saved_filter=data.saved_filter,
            lead_ids=data.lead_ids,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    stats = await _stats_for_group(db, group.id)
    ids = await member_lead_ids(db, group.id)
    return LeadGroupDetailResponse(
        **_to_response(group, stats).model_dump(),
        lead_ids=ids,
    )


@router.get("/{group_id}/leads", response_model=LeadListResponse)
async def get_lead_group_leads(
    group_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    sort_by: str = "lead_score",
    sort_order: str = "desc",
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Leads in dieser Gruppe (Ordner) — ohne kollidierende Listenfilter."""
    group = await get_group(db, group_id, tenant.tenant_id)
    if not group:
        raise HTTPException(404, "Gruppe nicht gefunden")
    leads, total = await list_group_leads(
        db,
        group_id,
        tenant.tenant_id,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    total_pages = (total + page_size - 1) // page_size if page_size else 0
    return LeadListResponse(
        items=[lead_to_response(l) for l in leads],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/{group_id}", response_model=LeadGroupDetailResponse)
async def get_lead_group(
    group_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    group = await get_group(db, group_id, tenant.tenant_id)
    if not group:
        raise HTTPException(404, "Gruppe nicht gefunden")
    stats = await _stats_for_group(db, group.id)
    ids = await member_lead_ids(db, group.id)
    return LeadGroupDetailResponse(
        **_to_response(group, stats).model_dump(),
        lead_ids=ids,
    )


@router.patch("/{group_id}", response_model=LeadGroupResponse)
async def patch_lead_group(
    group_id: int,
    data: LeadGroupUpdate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    group = await get_group(db, group_id, tenant.tenant_id)
    if not group:
        raise HTTPException(404, "Gruppe nicht gefunden")
    if data.name is not None:
        try:
            group.name = await ensure_group_name_available(db, tenant.tenant_id, data.name, exclude_group_id=group.id)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
    if data.saved_filter is not None:
        group.saved_filter = data.saved_filter
    try:
        await db.commit()
    except IntegrityError as exc:
        await handle_group_integrity_error(db, exc)
    await db.refresh(group)
    stats = await _stats_for_group(db, group.id)
    return _to_response(group, stats)


@router.delete("/{group_id}", response_model=LeadGroupDeleteResponse)
async def delete_lead_group(
    group_id: int,
    request: Request,
    delete_leads: bool = Query(
        False,
        description="True = alle Leads im Ordner endgültig löschen; False = nur Ordner, Leads bleiben",
    ),
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(require_admin()),
):
    from app.services.audit_service import audit_from_request

    try:
        result = await delete_group(
            db,
            group_id,
            tenant.tenant_id,
            delete_leads=delete_leads,
        )
    except ValueError as e:
        raise HTTPException(404, str(e))
    mode = "with_leads" if delete_leads else "folder_only"
    await audit_from_request(
        db,
        request,
        tenant,
        action="lead_group.delete",
        entity_type="lead_group",
        entity_id=str(group_id),
        summary=f"Ordner „{result['group_name']}“ gelöscht ({mode})",
        meta=result,
    )
    await db.commit()
    return LeadGroupDeleteResponse(**result)


@router.post("/{group_id}/members")
async def post_group_members(
    group_id: int,
    data: LeadGroupMembersUpdate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    group = await get_group(db, group_id, tenant.tenant_id)
    if not group:
        raise HTTPException(404, "Gruppe nicht gefunden")
    added = await add_members(db, tenant.tenant_id, group_id, data.lead_ids)
    stats = await _stats_for_group(db, group_id)
    return {"added": added, "stats": stats}


@router.delete("/{group_id}/members")
async def delete_group_members(
    group_id: int,
    data: LeadGroupMembersUpdate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    group = await get_group(db, group_id, tenant.tenant_id)
    if not group:
        raise HTTPException(404, "Gruppe nicht gefunden")
    removed = await remove_members(db, group_id, tenant.tenant_id, data.lead_ids)
    stats = await _stats_for_group(db, group_id)
    return {"removed": removed, "stats": stats}


@router.post("/{group_id}/sync-filter")
async def sync_group_from_filter(
    group_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Alle Leads gemäß gespeichertem Gruppen-Filter hinzufügen."""
    group = await get_group(db, group_id, tenant.tenant_id)
    if not group:
        raise HTTPException(404, "Gruppe nicht gefunden")
    if not group.saved_filter:
        raise HTTPException(400, "Gruppe hat keinen gespeicherten Filter")
    added = await add_all_from_saved_filter(db, group, tenant.tenant_id)
    stats = await _stats_for_group(db, group_id)
    return {"added": added, "stats": stats}
