"""Workspace-Einstellungen: Profil, Unternehmen, Domains, Regeln, Blacklist."""

from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.tenant import TenantContext, get_tenant_context
from app.models.email_suppression import EmailSuppression, SuppressionReason
from app.models.outreach_rule import OutreachDetectionRule, OutreachRuleKind
from app.schemas.workspace_settings import (
    OutreachRuleCreate,
    OutreachRuleResponse,
    OutreachRuleUpdate,
    OwnerProfileUpdate,
    SuppressionCreate,
    SuppressionListItem,
    WorkspaceCompanyUpdate,
    WorkspaceSettingsBundle,
)
from app.services.outreach_rules_service import ensure_default_rules
from app.services.workspace_settings_service import (
    build_settings_bundle,
    get_or_create_settings,
    update_owner_profile,
    update_workspace,
)

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=WorkspaceSettingsBundle)
async def get_settings(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    bundle = await build_settings_bundle(db, tenant)
    return WorkspaceSettingsBundle(**bundle)


@router.patch("/workspace", response_model=WorkspaceSettingsBundle)
async def patch_workspace(
    data: WorkspaceCompanyUpdate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    await update_workspace(db, tenant.tenant_id, data.model_dump(exclude_unset=True))
    await db.commit()
    bundle = await build_settings_bundle(db, tenant)
    return WorkspaceSettingsBundle(**bundle)


@router.patch("/profile", response_model=WorkspaceSettingsBundle)
async def patch_profile(
    data: OwnerProfileUpdate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    await update_owner_profile(
        db,
        tenant.tenant_id,
        display_name=data.display_name,
        avatar_url=data.avatar_url,
    )
    await db.commit()
    bundle = await build_settings_bundle(db, tenant)
    return WorkspaceSettingsBundle(**bundle)


@router.post("/profile/avatar", response_model=WorkspaceSettingsBundle)
async def upload_profile_avatar(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    from app.services.avatar_storage import save_tenant_avatar

    content = await file.read()
    try:
        url = save_tenant_avatar(
            tenant.tenant_id,
            content,
            file.content_type or "image/jpeg",
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    await update_owner_profile(
        db,
        tenant.tenant_id,
        display_name=None,
        avatar_url=url,
    )
    await db.commit()
    bundle = await build_settings_bundle(db, tenant)
    return WorkspaceSettingsBundle(**bundle)


@router.delete("/profile/avatar", response_model=WorkspaceSettingsBundle)
async def delete_profile_avatar(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    from app.services.avatar_storage import delete_tenant_avatar

    delete_tenant_avatar(tenant.tenant_id)
    await update_owner_profile(
        db,
        tenant.tenant_id,
        display_name=None,
        avatar_url="",
    )
    await db.commit()
    bundle = await build_settings_bundle(db, tenant)
    return WorkspaceSettingsBundle(**bundle)


@router.get("/rules", response_model=List[OutreachRuleResponse])
async def list_rules(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    rules = await ensure_default_rules(db, tenant.tenant_id)
    return [
        OutreachRuleResponse(
            id=r.id,
            rule_kind=r.rule_kind.value,
            label=r.label,
            pattern=r.pattern,
            enabled=r.enabled,
            priority=r.priority,
        )
        for r in rules
    ]


@router.post("/rules", response_model=OutreachRuleResponse, status_code=201)
async def create_rule(
    data: OutreachRuleCreate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        kind = OutreachRuleKind(data.rule_kind)
    except ValueError:
        raise HTTPException(400, "Ungültiger rule_kind")
    row = OutreachDetectionRule(
        tenant_id=tenant.tenant_id,
        rule_kind=kind,
        label=data.label.strip(),
        pattern=data.pattern.strip(),
        enabled=data.enabled,
        priority=data.priority,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return OutreachRuleResponse(
        id=row.id,
        rule_kind=row.rule_kind.value,
        label=row.label,
        pattern=row.pattern,
        enabled=row.enabled,
        priority=row.priority,
    )


@router.patch("/rules/{rule_id}", response_model=OutreachRuleResponse)
async def update_rule(
    rule_id: int,
    data: OutreachRuleUpdate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    row = await db.get(OutreachDetectionRule, rule_id)
    if not row or row.tenant_id != tenant.tenant_id:
        raise HTTPException(404, "Regel nicht gefunden")
    for key, val in data.model_dump(exclude_unset=True).items():
        setattr(row, key, val)
    await db.commit()
    await db.refresh(row)
    return OutreachRuleResponse(
        id=row.id,
        rule_kind=row.rule_kind.value,
        label=row.label,
        pattern=row.pattern,
        enabled=row.enabled,
        priority=row.priority,
    )


@router.delete("/rules/{rule_id}", status_code=204)
async def delete_rule(
    rule_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    row = await db.get(OutreachDetectionRule, rule_id)
    if not row or row.tenant_id != tenant.tenant_id:
        raise HTTPException(404, "Regel nicht gefunden")
    await db.delete(row)
    await db.commit()


@router.get("/suppressions", response_model=List[SuppressionListItem])
async def list_suppressions(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    result = await db.execute(
        select(EmailSuppression)
        .where(EmailSuppression.tenant_id == tenant.tenant_id)
        .order_by(EmailSuppression.detected_at.desc())
        .limit(200)
    )
    return [
        SuppressionListItem(
            id=r.id,
            email=r.email,
            reason=r.reason.value if hasattr(r.reason, "value") else str(r.reason),
            note=r.note,
            detected_at=r.detected_at.isoformat(),
            lead_id=r.lead_id,
        )
        for r in result.scalars().all()
    ]


@router.post("/suppressions", response_model=SuppressionListItem, status_code=201)
async def add_suppression(
    data: SuppressionCreate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    from app.services.campaign_performance_service import upsert_suppression

    email = data.email.strip().lower()
    if "@" not in email:
        raise HTTPException(400, "Ungültige E-Mail")
    row = await upsert_suppression(
        db,
        tenant_id=tenant.tenant_id,
        email=email,
        reason=SuppressionReason.MANUAL,
        note=data.note,
    )
    await db.commit()
    await db.refresh(row)
    return SuppressionListItem(
        id=row.id,
        email=row.email,
        reason=row.reason.value,
        note=row.note,
        detected_at=row.detected_at.isoformat(),
        lead_id=row.lead_id,
    )


@router.delete("/suppressions/{suppression_id}", status_code=204)
async def remove_suppression(
    suppression_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    row = await db.get(EmailSuppression, suppression_id)
    if not row or row.tenant_id != tenant.tenant_id:
        raise HTTPException(404, "Eintrag nicht gefunden")
    await db.delete(row)
    await db.commit()
