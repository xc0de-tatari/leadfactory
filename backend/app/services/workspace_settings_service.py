"""Workspace-Einstellungen laden & speichern."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.tenant import TenantContext
from app.models.email_campaign import EmailSender
from app.models.email_domain import EmailSendingDomain
from app.models.email_suppression import EmailSuppression
from app.models.tenant import Tenant, TenantMember, TenantRole
from app.models.workspace_settings import TenantWorkspaceSettings
from app.services.outreach_rules_service import ensure_default_rules, get_tenant_rules


async def get_or_create_settings(
    db: AsyncSession, tenant_id: uuid.UUID, tenant_name: str
) -> TenantWorkspaceSettings:
    row = await db.get(TenantWorkspaceSettings, tenant_id)
    if row:
        return row
    row = TenantWorkspaceSettings(
        tenant_id=tenant_id,
        owner_display_name=tenant_name,
        company_name=tenant_name,
        company_country="Deutschland",
    )
    db.add(row)
    await db.flush()
    return row


async def build_settings_bundle(
    db: AsyncSession, tenant: TenantContext
) -> Dict[str, Any]:
    t = await db.get(Tenant, tenant.tenant_id)
    ws = await get_or_create_settings(db, tenant.tenant_id, t.name if t else tenant.name)
    await ensure_default_rules(db, tenant.tenant_id)
    rules = await get_tenant_rules(db, tenant.tenant_id)

    domains = (
        await db.execute(
            select(EmailSendingDomain)
            .where(EmailSendingDomain.tenant_id == tenant.tenant_id)
            .order_by(EmailSendingDomain.created_at.desc())
        )
    ).scalars().all()

    senders = (
        await db.execute(
            select(EmailSender)
            .where(EmailSender.tenant_id == tenant.tenant_id)
            .order_by(EmailSender.created_at.desc())
        )
    ).scalars().all()

    suppression_count = (
        await db.execute(
            select(func.count(EmailSuppression.id)).where(
                EmailSuppression.tenant_id == tenant.tenant_id
            )
        )
    ).scalar() or 0

    owner_role = tenant.role.value if tenant.role else None
    if not owner_role and tenant.user_id:
        mem = await db.execute(
            select(TenantMember).where(
                TenantMember.tenant_id == tenant.tenant_id,
                TenantMember.user_id == tenant.user_id,
            )
        )
        m = mem.scalar_one_or_none()
        if m:
            owner_role = m.role.value

    return {
        "tenant_slug": tenant.slug,
        "tenant_name": t.name if t else tenant.name,
        "workspace": _workspace_dict(ws),
        "owner": {
            "user_id": str(tenant.user_id) if tenant.user_id else "local",
            "display_name": ws.owner_display_name or (t.name if t else tenant.name),
            "avatar_url": ws.owner_avatar_url,
            "role": owner_role,
        },
        "rules": [_rule_dict(r) for r in rules],
        "sending_domains": [
            {
                "id": d.id,
                "domain": d.domain,
                "status": d.status.value if hasattr(d.status, "value") else str(d.status),
            }
            for d in domains
        ],
        "senders": [
            {
                "id": s.id,
                "from_email": s.from_email,
                "from_name": s.from_name,
                "daily_limit": s.daily_limit,
                "is_active": s.is_active,
                "is_default": ws.default_sender_id == s.id,
            }
            for s in senders
        ],
        "suppression_count": suppression_count,
    }


def _workspace_dict(ws: TenantWorkspaceSettings) -> dict:
    return {
        "company_name": ws.company_name,
        "company_email": ws.company_email,
        "company_phone": ws.company_phone,
        "company_street": ws.company_street,
        "company_postal_code": ws.company_postal_code,
        "company_city": ws.company_city,
        "company_country": ws.company_country,
        "auto_blacklist_on_auto_reply": ws.auto_blacklist_on_auto_reply,
        "auto_blacklist_on_bounce": ws.auto_blacklist_on_bounce,
        "default_sender_id": ws.default_sender_id,
        "updated_at": ws.updated_at.isoformat() if ws.updated_at else None,
    }


def _rule_dict(r) -> dict:
    return {
        "id": r.id,
        "rule_kind": r.rule_kind.value,
        "label": r.label,
        "pattern": r.pattern,
        "enabled": r.enabled,
        "priority": r.priority,
    }


async def update_workspace(
    db: AsyncSession, tenant_id: uuid.UUID, data: dict
) -> TenantWorkspaceSettings:
    ws = await get_or_create_settings(db, tenant_id, "")
    for key in (
        "company_name",
        "company_email",
        "company_phone",
        "company_street",
        "company_postal_code",
        "company_city",
        "company_country",
        "auto_blacklist_on_auto_reply",
        "auto_blacklist_on_bounce",
        "default_sender_id",
    ):
        if key in data:
            setattr(ws, key, data[key])
    ws.updated_at = datetime.utcnow()
    await db.flush()
    return ws


async def update_owner_profile(
    db: AsyncSession, tenant_id: uuid.UUID, *, display_name: Optional[str], avatar_url: Optional[str]
) -> TenantWorkspaceSettings:
    t = await db.get(Tenant, tenant_id)
    ws = await get_or_create_settings(db, tenant_id, t.name if t else "")
    if display_name is not None:
        ws.owner_display_name = display_name.strip() or None
    if avatar_url is not None:
        ws.owner_avatar_url = avatar_url.strip() or None
    ws.updated_at = datetime.utcnow()
    await db.flush()
    return ws
