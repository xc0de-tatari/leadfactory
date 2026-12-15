"""Audit-Einträge schreiben & lesen."""

from __future__ import annotations

import json
import uuid
from typing import Any, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog
from app.core.tenant import TenantContext


async def audit_from_request(
    db: AsyncSession,
    request,
    tenant: TenantContext,
    *,
    action: str,
    entity_type: str,
    summary: str,
    entity_id: Optional[str] = None,
    meta: Optional[dict[str, Any]] = None,
) -> None:
    from app.core.request_context import get_client_ip, get_request_id

    await write_audit(
        db,
        tenant_id=tenant.tenant_id,
        user_id=tenant.user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        summary=summary,
        meta=meta,
        ip_address=get_client_ip(request),
        request_id=get_request_id(request),
    )


async def write_audit(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    action: str,
    entity_type: str,
    summary: str,
    entity_id: Optional[str] = None,
    user_id: Optional[uuid.UUID] = None,
    meta: Optional[dict[str, Any]] = None,
    ip_address: Optional[str] = None,
    request_id: Optional[str] = None,
) -> None:
    row = AuditLog(
        tenant_id=tenant_id,
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        summary=summary[:500],
        meta_json=json.dumps(meta, ensure_ascii=False) if meta else None,
        ip_address=ip_address,
        request_id=request_id,
    )
    db.add(row)
    await db.flush()


async def list_audit_logs(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    *,
    limit: int = 100,
    offset: int = 0,
) -> List[AuditLog]:
    result = await db.execute(
        select(AuditLog)
        .where(AuditLog.tenant_id == tenant_id)
        .order_by(AuditLog.created_at.desc())
        .offset(offset)
        .limit(min(limit, 500))
    )
    return list(result.scalars().all())
