"""Authenticated purchase-to-workspace bridge; guest downloads remain separate."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.auth_user import require_bearer_user
from app.core.database import get_db
from app.core.tenant import TenantContext, get_tenant_context
from app.services.supabase_admin import SupabaseAuthUser
from app.services.purchase_workspace_service import import_purchase

router = APIRouter(prefix="/api/shop", tags=["purchase-workspace"])


@router.post("/orders/{token}/workspace-import")
async def workspace_import(token: str, db: AsyncSession = Depends(get_db),
                           ctx: TenantContext = Depends(get_tenant_context),
                           user: SupabaseAuthUser = Depends(require_bearer_user)):
    return await import_purchase(db, token, ctx, user)
