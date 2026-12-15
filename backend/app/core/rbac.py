"""Rollen-basierte Zugriffskontrolle."""

from __future__ import annotations

from typing import Iterable

from fastapi import Depends

from app.core.exceptions import ForbiddenError
from app.core.tenant import TenantContext, get_tenant_context
from app.models.tenant import TenantRole


def _role_level(role: TenantRole) -> int:
    order = {TenantRole.OWNER: 3, TenantRole.ADMIN: 2, TenantRole.MEMBER: 1}
    return order.get(role, 0)


def require_roles(*allowed: TenantRole):
    """FastAPI-Dependency: mindestens eine der Rollen (header-Mode: erlaubt alles)."""

    async def _check(tenant: TenantContext = Depends(get_tenant_context)) -> TenantContext:
        from app.core.config import settings

        if not settings.is_jwt_auth:
            return tenant
        if not tenant.role:
            raise ForbiddenError("Rolle nicht gesetzt")
        if tenant.role not in allowed:
            raise ForbiddenError(
                f"Diese Aktion erfordert: {', '.join(r.value for r in allowed)}",
                code="insufficient_role",
            )
        return tenant

    return _check


def require_admin():
    return require_roles(TenantRole.OWNER, TenantRole.ADMIN)


def can_manage_workspace(tenant: TenantContext) -> bool:
    from app.core.config import settings

    if not settings.is_jwt_auth:
        return True
    return tenant.role in (TenantRole.OWNER, TenantRole.ADMIN)
