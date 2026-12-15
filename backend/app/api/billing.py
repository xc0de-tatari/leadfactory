"""Pläne, Nutzung, Stripe Checkout."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.billing.plans import all_plans_public
from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import AppError
from app.core.tenant import TenantContext, get_tenant_context
from app.models.tenant import TenantRole
from app.schemas.billing import (
    BillingUsageResponse,
    CheckoutRequest,
    CheckoutResponse,
    DevActivateRequest,
    PlanPublicItem,
    PlansPublicResponse,
    SyncCheckoutRequest,
)
from app.services.billing_service import activate_tenant_plan, build_usage_payload
from app.services.billing_stripe_service import (
    create_checkout_session,
    create_customer_portal,
    sync_subscription_event,
    stripe_configured,
    sync_subscription_checkout,
)

router = APIRouter(prefix="/api/billing", tags=["billing"])


def can_manage_billing(tenant: TenantContext) -> bool:
    return tenant.role in (TenantRole.OWNER, TenantRole.ADMIN) or (
        not settings.is_jwt_auth and settings.deploy_env != "production"
    )


def require_billing_manager(tenant: TenantContext) -> None:
    if not can_manage_billing(tenant):
        raise AppError("Nur Workspace-Inhaber und Administratoren können Zahlungen verwalten.",
                       code="billing_role_required", status_code=403)


@router.get("/plans", response_model=PlansPublicResponse)
async def list_plans():
    return PlansPublicResponse(
        plans=[PlanPublicItem(**p) for p in all_plans_public()],
        payment_required=True,
    )


@router.get("/usage", response_model=BillingUsageResponse)
async def billing_usage(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    data = await build_usage_payload(db, tenant.tenant_id)
    data["can_manage_billing"] = can_manage_billing(tenant)
    return BillingUsageResponse(**data)


@router.post("/checkout", response_model=CheckoutResponse)
async def billing_checkout(
    body: CheckoutRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    from app.models.tenant import Tenant

    require_billing_manager(tenant)
    row = await db.get(Tenant, tenant.tenant_id)
    if not row:
        raise AppError("Workspace nicht gefunden", status_code=404)
    from app.services.subscription_contract_service import acceptance_snapshot
    acceptance = acceptance_snapshot(plan_slug=body.plan_slug, terms_version=body.terms_version,
        terms_accepted=body.terms_accepted, early_service_requested=body.early_service_requested,
        actor_user_id=tenant.user_id)
    url = await create_checkout_session(db, row, body.plan_slug, contract_acceptance=acceptance)
    return CheckoutResponse(checkout_url=url)


@router.post("/sync-checkout", response_model=BillingUsageResponse)
async def billing_sync_checkout(
    body: SyncCheckoutRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """
    Nach Stripe-Redirect: Session verifizieren und Plan aktivieren,
    falls der Webhook noch nicht angekommen ist.
    """
    from app.models.tenant import Tenant

    row = await db.get(Tenant, tenant.tenant_id)
    if not row:
        raise AppError("Workspace nicht gefunden", status_code=404)
    await sync_subscription_checkout(db, row, body.session_id.strip())
    data = await build_usage_payload(db, tenant.tenant_id)
    data["can_manage_billing"] = can_manage_billing(tenant)
    return BillingUsageResponse(**data)


@router.post("/dev-activate", response_model=BillingUsageResponse)
async def billing_dev_activate(
    body: DevActivateRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Lokal: Plan ohne Stripe freischalten (BILLING_ALLOW_DEV_ACTIVATE=true)."""
    if settings.deploy_env == "production" or not settings.billing_allow_dev_activate:
        raise AppError("Nicht verfügbar", status_code=403)
    from app.models.tenant import Tenant

    row = await db.get(Tenant, tenant.tenant_id)
    if not row:
        raise AppError("Workspace nicht gefunden", status_code=404)
    activate_tenant_plan(row, body.plan_slug)
    await db.commit()
    data = await build_usage_payload(db, tenant.tenant_id)
    data["can_manage_billing"] = can_manage_billing(tenant)
    return BillingUsageResponse(**data)


@router.get("/stripe-configured")
async def billing_stripe_status():
    return {
        "configured": stripe_configured(),
        "webhook_configured": bool(settings.stripe_webhook_secret.strip()),
        "products_configured": bool(
            settings.stripe_product_starter.strip()
            and settings.stripe_product_growth.strip()
            and settings.stripe_product_agency.strip()
        ),
    }


@router.post("/portal")
async def billing_portal(db: AsyncSession = Depends(get_db), tenant: TenantContext = Depends(get_tenant_context)):
    require_billing_manager(tenant)
    from app.models.tenant import Tenant
    row = await db.get(Tenant, tenant.tenant_id)
    if not row:
        raise AppError("Workspace nicht gefunden", status_code=404)
    return {"portal_url": await create_customer_portal(db, row)}


@router.post("/refresh", response_model=BillingUsageResponse)
async def billing_refresh(db: AsyncSession = Depends(get_db), tenant: TenantContext = Depends(get_tenant_context)):
    from app.models.tenant import Tenant
    row = await db.get(Tenant, tenant.tenant_id)
    if not row:
        raise AppError("Workspace nicht gefunden", status_code=404)
    subscription_id = row.stripe_subscription_id
    await db.commit()
    if subscription_id and stripe_configured():
        await sync_subscription_event(db, "customer.subscription.updated", {"id": subscription_id})
    data = await build_usage_payload(db, tenant.tenant_id)
    data["can_manage_billing"] = can_manage_billing(tenant)
    return BillingUsageResponse(**data)


@router.get("/subscription-terms")
async def subscription_terms():
    from app.services.subscription_contract_service import contract_public
    return contract_public()


@router.get("/contracts/{contract_id}/confirmation")
async def subscription_confirmation(contract_id: str, db: AsyncSession = Depends(get_db), tenant: TenantContext = Depends(get_tenant_context)):
    require_billing_manager(tenant)
    from uuid import UUID
    from sqlalchemy import select
    from fastapi.responses import PlainTextResponse
    from app.models.subscription_contract import SubscriptionContract
    from app.services.subscription_contract_service import contract_confirmation_text
    try:
        reference = UUID(contract_id)
    except ValueError:
        raise AppError("Vertrag nicht gefunden", status_code=404)
    record = (await db.execute(select(SubscriptionContract).where(
        SubscriptionContract.id == reference, SubscriptionContract.tenant_id == tenant.tenant_id))).scalar_one_or_none()
    if not record or not record.confirmed_at:
        raise AppError("Vertragsbestätigung noch nicht verfügbar", status_code=404)
    return PlainTextResponse(contract_confirmation_text(record), headers={
        "Content-Disposition": f'attachment; filename="leadfactory-vertrag-{record.id}.txt"',
        "Cache-Control": "private, no-store"})
