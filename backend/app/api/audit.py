"""Enterprise Audit-Log API."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rbac import require_admin
from app.core.tenant import TenantContext
from app.models.audit_log import AuditLog
from app.schemas.audit import AuditLogItem, AuditLogListResponse
from app.services.audit_service import list_audit_logs

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("/logs", response_model=AuditLogListResponse)
async def get_audit_logs(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(require_admin()),
):
    rows = await list_audit_logs(db, tenant.tenant_id, limit=limit, offset=offset)
    total = (
        await db.execute(
            select(func.count(AuditLog.id)).where(AuditLog.tenant_id == tenant.tenant_id)
        )
    ).scalar() or 0
    return AuditLogListResponse(
        items=[
            AuditLogItem(
                id=r.id,
                action=r.action,
                entity_type=r.entity_type,
                entity_id=r.entity_id,
                summary=r.summary,
                user_id=str(r.user_id) if r.user_id else None,
                request_id=r.request_id,
                created_at=r.created_at,
            )
            for r in rows
        ],
        total=int(total),
    )
