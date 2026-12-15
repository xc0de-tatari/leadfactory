"""Stripe Checkout — Monatsabo aktivieren."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.billing.plans import PLANS, get_plan
from app.core.config import settings
from app.core.exceptions import AppError
from app.models.tenant import Tenant
from app.services.billing_service import activate_tenant_plan

log = logging.getLogger("leadfactory.billing")


def stripe_configured() -> bool:
    return bool(settings.stripe_secret_key.strip())


async def create_checkout_session(
    db: AsyncSession,
    tenant: Tenant,
    plan_slug: str,
    *,
    customer_email: Optional[str] = None,
    contract_acceptance: Optional[dict] = None,
) -> str:
    from app.services.subscription_contract_service import require_contract_readiness
    require_contract_readiness()
    if settings.deploy_env == "production" and not contract_acceptance:
        raise AppError("Vertragszustimmung fehlt", code="subscription_consent_required", status_code=422)
    if plan_slug not in PLANS:
        raise AppError("Unbekannter Plan", code="invalid_plan", status_code=400)
    if not stripe_configured():
        raise AppError(
            "Online-Zahlung ist noch nicht konfiguriert (STRIPE_SECRET_KEY).",
            code="stripe_not_configured",
            status_code=503,
        )

    import stripe
    stripe.api_key = settings.stripe_secret_key
    tenant_id = tenant.id
    plan = get_plan(plan_slug)
    base = settings.app_public_url.rstrip("/")
    success = (
        f"{base}/app?billing=success&plan={plan_slug}"
        "&session_id={CHECKOUT_SESSION_ID}"
    )
    cancel = f"{base}/app?billing=cancel"

    price_data: dict = {
        "currency": "eur",
        "tax_behavior": "inclusive",
        "unit_amount": plan.price_eur_month * 100,
        "recurring": {"interval": "month"},
    }
    product_id = settings.stripe_product_id_for_plan(plan_slug)
    if product_id:
        price_data["product"] = product_id
    else:
        price_data["product_data"] = {
            "name": f"LeadFactory {plan.label}",
            "description": (
                f"{plan.discover_per_month} Discover/Monat + "
                f"{plan.welcome_bonus_discover} Bonus-Discover, "
                f"{plan.mails_per_month:,} E-Mails/Monat"
            ).replace(",", "."),
        }

    proposed = dict(
        mode="subscription",
        locale="de",
        custom_text={"submit": {"message": (
            f"{plan.label}: {plan.price_eur_month} EUR monatlich inkl. MwSt. "
            "Automatische monatliche Verlängerung. Kündigung jederzeit zum Ende des bezahlten Zeitraums. "
            "Software-Dienstleistung; Widerrufsrecht erlischt nicht allein mit Nutzungsbeginn."
        )}},
        client_reference_id=str(tenant_id),
        customer_email=customer_email,
        metadata={"tenant_id": str(tenant_id), "plan_slug": plan_slug},
        subscription_data={"metadata": {"tenant_id": str(tenant_id), "plan_slug": plan_slug}},
        line_items=[{"price_data": price_data, "quantity": 1}],
        success_url=success,
        cancel_url=cancel,
        expires_at=int(datetime.now(timezone.utc).timestamp()) + 3600,
    )
    # Commit the claim before any Stripe request. A lost response can be retried with
    # the exact same payload/key; a different plan cannot create a parallel charge.
    for _ in range(2):
        row = (await db.execute(select(Tenant).where(Tenant.id == tenant_id)
                               .with_for_update().execution_options(populate_existing=True))).scalar_one()
        if row.billing_active:
            raise AppError("Dieser Workspace hat bereits ein aktives Abonnement.",
                           code="subscription_already_active", status_code=409)
        if not row.checkout_attempt_id:
            row.checkout_attempt_id = str(uuid4())
            row.checkout_plan_slug = plan_slug
            proposed["metadata"]["checkout_attempt_id"] = row.checkout_attempt_id
            row.checkout_request_json = proposed
            row.checkout_attempt_started_at = datetime.utcnow()
            row.checkout_session_id = None
            if contract_acceptance:
                from app.models.subscription_contract import SubscriptionContract
                db.add(SubscriptionContract(tenant_id=tenant_id, checkout_attempt_id=row.checkout_attempt_id,
                                           terms_version=contract_acceptance["version"], evidence_json=contract_acceptance))
        attempt_id = row.checkout_attempt_id
        pending_plan = row.checkout_plan_slug
        request_payload = dict(row.checkout_request_json or {})
        session_id = row.checkout_session_id
        started_at = row.checkout_attempt_started_at
        subscription_id = row.stripe_subscription_id
        await db.commit()

        try:
            if subscription_id:
                existing = await asyncio.to_thread(stripe.Subscription.retrieve, subscription_id)
                if existing.get("status") not in ("canceled", "incomplete_expired"):
                    raise AppError("Bitte verwalten Sie Ihr bestehendes Abonnement im Kundenportal.",
                                   code="subscription_already_exists", status_code=409)
            if session_id:
                session = await asyncio.to_thread(stripe.checkout.Session.retrieve, session_id)
            else:
                if pending_plan != plan_slug:
                    raise AppError("Ein Checkout für einen anderen Plan wird bereits vorbereitet. Bitte schließen Sie diesen zuerst ab.",
                                   code="checkout_already_pending", status_code=409)
                # Stripe may prune idempotency keys after 24 hours. Never create a
                # second subscription when the outcome of the old attempt is unknown.
                if not started_at or datetime.utcnow() - started_at >= timedelta(hours=23):
                    raise AppError("Der Zahlungsversuch muss vor einem neuen Checkout abgeglichen werden.",
                                   code="checkout_reconciliation_required", status_code=409)
                session = await asyncio.to_thread(stripe.checkout.Session.create,
                    **request_payload, idempotency_key=f"subscription-{attempt_id}")
                row = (await db.execute(select(Tenant).where(Tenant.id == tenant_id)
                                       .with_for_update().execution_options(populate_existing=True))).scalar_one()
                if row.checkout_attempt_id != attempt_id:
                    raise AppError("Zahlungsversuch hat sich geändert; bitte neu laden.", status_code=409)
                row.checkout_session_id = session.id
                await db.commit()
        except stripe.error.StripeError as exc:
            log.warning("Stripe checkout failed tenant_id=%s plan=%s", tenant_id, plan_slug)
            raise AppError("Stripe-Checkout ist derzeit nicht verfügbar. Bitte denselben Zahlungsversuch erneut öffnen.",
                           code="stripe_checkout_failed", status_code=502) from exc

        if session.get("status") == "expired":
            row = (await db.execute(select(Tenant).where(Tenant.id == tenant_id)
                                   .with_for_update().execution_options(populate_existing=True))).scalar_one()
            if row.checkout_attempt_id == attempt_id:
                row.checkout_attempt_id = None
                row.checkout_plan_slug = None
                row.checkout_request_json = None
                row.checkout_session_id = None
                row.checkout_attempt_started_at = None
            await db.commit()
            continue
        if session.get("status") == "complete":
            await activate_subscription_from_session(db, session, expected_tenant_id=tenant_id)
            raise AppError("Dieser Checkout wurde bereits abgeschlossen. Bitte aktualisieren Sie Ihren Workspace.",
                           code="checkout_already_completed", status_code=409)
        if pending_plan != plan_slug:
            raise AppError("Ein Checkout für einen anderen Plan ist noch offen. Bitte schließen Sie diesen ab oder warten Sie bis zum Ablauf.",
                           code="checkout_already_pending", status_code=409)
        if session.get("status") != "open" or not session.get("url"):
            raise AppError("Stripe Checkout konnte nicht geöffnet werden", status_code=502)
        return session.url
    raise AppError("Checkout abgelaufen; bitte erneut versuchen.", status_code=409)


def subscription_checkout_paid(session: dict) -> bool:
    """True wenn Stripe-Checkout abgeschlossen und bezahlt (Abo)."""
    if session.get("mode") != "subscription":
        return False
    if session.get("status") != "complete":
        return False
    return session.get("payment_status") in ("paid", "no_payment_required")


def _tenant_id_from_session(session: dict) -> Optional[str]:
    meta = session.get("metadata") or {}
    return session.get("client_reference_id") or meta.get("tenant_id")


def _plan_slug_from_session(session: dict) -> Optional[str]:
    meta = session.get("metadata") or {}
    return meta.get("plan_slug")


async def activate_subscription_from_session(
    db: AsyncSession,
    session: dict,
    *,
    expected_tenant_id: Optional[UUID] = None,
) -> bool:
    """
    Plan aus Stripe-Session aktivieren. Idempotent.
    Gibt True zurück wenn billing_active nach dem Aufruf gilt.
    """
    meta = session.get("metadata") or {}
    if meta.get("order_type") == "database_shop":
        if expected_tenant_id is not None:
            raise AppError("Keine Abonnement-Zahlung", status_code=400)
        from app.services.database_shop_stripe_service import handle_database_shop_checkout

        await handle_database_shop_checkout(db, session)
        return True

    if not subscription_checkout_paid(session):
        return False

    tenant_id_raw = _tenant_id_from_session(session)
    plan_slug = _plan_slug_from_session(session)
    if not tenant_id_raw or not plan_slug:
        log.warning("Stripe checkout ohne tenant_id/plan_slug: %s", session.get("id"))
        return False

    tenant_uuid = UUID(str(tenant_id_raw))
    if expected_tenant_id and tenant_uuid != expected_tenant_id:
        raise AppError(
            "Checkout gehört nicht zu diesem Workspace",
            code="checkout_tenant_mismatch",
            status_code=403,
        )

    tenant = (await db.execute(select(Tenant).where(Tenant.id == tenant_uuid).with_for_update())).scalar_one_or_none()
    if not tenant:
        log.warning("Stripe checkout tenant missing: %s", tenant_id_raw)
        return False

    if plan_slug not in PLANS or session.get("currency") != "eur":
        raise AppError("Ungültiger Abonnement-Plan", status_code=409)
    if session.get("amount_total") != get_plan(plan_slug).price_eur_month * 100:
        raise AppError("Abonnement-Betrag stimmt nicht überein", status_code=409)
    subscription_id = session.get("subscription")
    if not isinstance(subscription_id, str) or not subscription_id:
        raise AppError("Abonnement-Referenz fehlt", status_code=409)
    import stripe
    stripe.api_key = settings.stripe_secret_key
    if tenant.stripe_subscription_id and tenant.stripe_subscription_id != subscription_id:
        existing = stripe.Subscription.retrieve(tenant.stripe_subscription_id)
        if existing.get("status") not in ("canceled", "incomplete_expired"):
            raise AppError("Workspace hat bereits ein anderes Abonnement", status_code=409)
    subscription = stripe.Subscription.retrieve(subscription_id)
    if subscription.get("customer") != session.get("customer"):
        raise AppError("Abonnement-Kunde stimmt nicht überein", status_code=409)
    if tenant.checkout_attempt_id and (
        meta.get("checkout_attempt_id") != tenant.checkout_attempt_id
        or (tenant.checkout_session_id and tenant.checkout_session_id != session.get("id"))
    ):
        raise AppError("Checkout stimmt nicht mit dem offenen Zahlungsversuch überein", status_code=409)
    from app.services.subscription_contract_service import confirm_contract_before_activation
    await confirm_contract_before_activation(db, session)
    # Confirmation releases the transaction; reacquire and refresh before granting access.
    tenant = (await db.execute(select(Tenant).where(Tenant.id == tenant_uuid)
                              .with_for_update().execution_options(populate_existing=True))).scalar_one()
    tenant.stripe_subscription_id = subscription_id
    tenant.stripe_customer_id = session.get("customer")
    if not tenant.welcome_credits_granted and subscription.get("status") == "active":
        activate_tenant_plan(tenant, plan_slug)
    tenant.plan_slug = plan_slug
    _apply_subscription_state(tenant, subscription)
    tenant.checkout_attempt_id = None
    tenant.checkout_plan_slug = None
    tenant.checkout_request_json = None
    tenant.checkout_session_id = None
    tenant.checkout_attempt_started_at = None
    await db.commit()
    return bool(tenant.billing_active)


def _apply_subscription_state(tenant: Tenant, subscription: dict) -> None:
    status = subscription.get("status", "unknown")
    start = subscription.get("current_period_start")
    end = subscription.get("current_period_end")
    tenant.stripe_subscription_status = status
    tenant.subscription_period_end = datetime.fromtimestamp(end, timezone.utc).replace(tzinfo=None) if end else None
    tenant.billing_active = bool(status == "active" and tenant.subscription_period_end
                                 and tenant.subscription_period_end > datetime.utcnow())
    if start:
        period = datetime.fromtimestamp(start, timezone.utc).date()
        if tenant.billing_period_start != period:
            tenant.billing_period_start = period
            tenant.discover_used = 0
            tenant.mails_sent_period = 0


async def sync_subscription_event(db: AsyncSession, event_type: str, obj: dict) -> None:
    subscription_id = obj.get("id") if event_type.startswith("customer.subscription.") else obj.get("subscription")
    if not subscription_id:
        return
    tenant = (await db.execute(select(Tenant).where(
        Tenant.stripe_subscription_id == subscription_id
    ).with_for_update())).scalar_one_or_none()
    if not tenant:
        # Checkout activation retrieves current Stripe state, including any earlier cancellation.
        return
    import stripe
    stripe.api_key = settings.stripe_secret_key
    # Fetch current state so delayed/replayed events cannot resurrect cancelled access.
    # Release the row before the external request, then verify ownership again.
    await db.commit()
    try:
        subscription = await asyncio.to_thread(stripe.Subscription.retrieve, subscription_id)
    except stripe.error.StripeError as exc:
        raise AppError("Abostatus konnte nicht aktualisiert werden. Bitte erneut versuchen.",
                       code="billing_refresh_failed", status_code=502) from exc
    tenant = (await db.execute(select(Tenant).where(
        Tenant.stripe_subscription_id == subscription_id
    ).with_for_update().execution_options(populate_existing=True))).scalar_one_or_none()
    if tenant:
        _apply_subscription_state(tenant, subscription)
    await db.commit()


async def handle_checkout_completed(db: AsyncSession, session: dict) -> None:
    await activate_subscription_from_session(db, session)


async def sync_subscription_checkout(
    db: AsyncSession,
    tenant: Tenant,
    session_id: str,
) -> bool:
    """Client-Fallback: Stripe-Session abrufen wenn Webhook noch nicht ankam."""
    if not stripe_configured():
        raise AppError(
            "Online-Zahlung ist noch nicht konfiguriert (STRIPE_SECRET_KEY).",
            code="stripe_not_configured",
            status_code=503,
        )
    import stripe

    stripe.api_key = settings.stripe_secret_key
    try:
        session = stripe.checkout.Session.retrieve(session_id)
    except stripe.error.StripeError as exc:
        log.warning("Stripe session retrieve failed error_type=%s", type(exc).__name__)
        raise AppError(
            "Die Zahlung konnte noch nicht geprüft werden. Bitte erneut versuchen.",
            code="stripe_session_failed",
            status_code=502,
        ) from exc

    return await activate_subscription_from_session(
        db,
        session,
        expected_tenant_id=tenant.id,
    )


async def create_customer_portal(db: AsyncSession, tenant: Tenant) -> str:
    """Create a short-lived Stripe-hosted session for the workspace's own customer."""
    if not stripe_configured():
        raise AppError("Abonnementverwaltung derzeit nicht verfügbar.", status_code=503)
    customer_id = tenant.stripe_customer_id
    if not customer_id:
        raise AppError("Für diesen Workspace ist noch kein Zahlungskonto zugeordnet.",
                       code="billing_customer_missing", status_code=409)
    await db.commit()
    import stripe
    stripe.api_key = settings.stripe_secret_key
    portal_configuration = settings.stripe_portal_configuration_id.strip()
    if settings.deploy_env == "production" and not portal_configuration:
        raise AppError("Die Abonnementverwaltung ist derzeit nicht verfügbar. Bitte wenden Sie sich an den Support.",
                       code="billing_portal_not_configured", status_code=503)
    try:
        session = await asyncio.to_thread(stripe.billing_portal.Session.create,
            customer=customer_id, return_url=settings.app_public_url.rstrip("/") + "/app?billing=portal",
            **({"configuration": portal_configuration} if portal_configuration else {}))
    except stripe.error.StripeError as exc:
        raise AppError("Die Abonnementverwaltung ist derzeit nicht verfügbar. Bitte wenden Sie sich an den Support.",
                       code="billing_portal_unavailable", status_code=502) from exc
    from urllib.parse import urlparse
    url = session.get("url", "")
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != "billing.stripe.com":
        raise AppError("Ungültige Adresse der Abonnementverwaltung.", status_code=502)
    return url
