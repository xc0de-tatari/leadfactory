"""Stripe Einmalzahlung — Datenbank-Shop."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError

from app.billing.database_shop_pricing import QUALITY_LABELS
from app.core.config import settings
from app.core.exceptions import AppError
from app.models.database_order import DatabaseOrder
from app.services.billing_stripe_service import stripe_configured
from app.services.database_shop_service import create_shop_order, mark_order_paid

from app.services.consumer_checkout import acceptance_snapshot

log = logging.getLogger("leadfactory.shop.stripe")


async def create_database_shop_checkout(
    db: AsyncSession,
    *,
    checkout_request_id: str,
    industry: str,
    bundesland: str | None,
    city: str | None,
    quantity: int,
    quality_tier: str,
    customer_email: str,
    customer_name: str | None = None,
    customer_company: str | None = None,
    expected_price_eur_cents: int | None = None,
    terms_version: str | None = None,
    terms_accepted: bool = False,
    immediate_delivery: bool = False,
    withdrawal_acknowledged: bool = False,
) -> tuple[DatabaseOrder, str]:
    acceptance = acceptance_snapshot(terms_version=terms_version, terms_accepted=terms_accepted,
                                     immediate_delivery=immediate_delivery,
                                     withdrawal_acknowledged=withdrawal_acknowledged)
    if not stripe_configured():
        raise AppError(
            "Online-Zahlung ist noch nicht konfiguriert (STRIPE_SECRET_KEY).",
            code="stripe_not_configured",
            status_code=503,
        )

    request_id = str(UUID(str(checkout_request_id)))
    order = (await db.execute(select(DatabaseOrder).where(
        DatabaseOrder.checkout_request_id == request_id))).scalar_one_or_none()
    if not order:
        try:
            order = await create_shop_order(
                db, industry=industry, bundesland=bundesland, city=city, quantity=quantity,
                quality_tier=quality_tier, customer_email=customer_email,
                customer_name=customer_name, customer_company=customer_company,
                expected_price_eur_cents=expected_price_eur_cents, checkout_request_id=request_id,
            )
            order.filters_json = {**(order.filters_json or {}), "_checkout_acceptance": acceptance}
            await db.commit()
        except IntegrityError:
            # Concurrent browser retries converge on the unique persisted order.
            await db.rollback()
            order = (await db.execute(select(DatabaseOrder).where(
                DatabaseOrder.checkout_request_id == request_id))).scalar_one_or_none()
            if not order:
                raise
    normalized = lambda value: (value or "").strip()
    matches = (order.customer_email == customer_email.strip().lower()
        and order.industry == industry.strip() and normalized(order.bundesland) == normalized(bundesland)
        and normalized(order.city) == normalized(city) and order.quantity_requested == quantity
        and order.quality_tier == quality_tier
        and normalized(order.customer_name) == normalized(customer_name)
        and normalized(order.customer_company) == normalized(customer_company)
        and (expected_price_eur_cents is None or order.price_eur_cents == expected_price_eur_cents))
    if not matches:
        raise AppError("Dieser Zahlungsversuch gehört zu einem anderen Warenkorb.",
                       code="checkout_request_conflict", status_code=409)
    if order.status != "pending_payment":
        raise AppError("Diese Bestellung wurde bereits bezahlt. Bitte nutzen Sie die Bestellbestätigung.",
                       code="checkout_already_completed", status_code=409)

    import stripe

    stripe.api_key = settings.stripe_secret_key
    base = settings.app_public_url.rstrip("/")
    success = f"{base}/datenbank/erfolg?t={order.download_token}"
    cancel = f"{base}/#datenbanken"

    region = order.city or order.bundesland or "Deutschland"
    tier_label = QUALITY_LABELS.get(order.quality_tier, order.quality_tier)
    description = (
        f"{order.industry} · {region} · {order.deliver_quantity} Leads · {tier_label}"
    )
    price_eur = order.price_eur_cents / 100

    proposed = dict(
        mode="payment",
        customer_email=order.customer_email,
        client_reference_id=str(order.id),
        metadata={
            "order_type": "database_shop",
            "order_id": str(order.id),
            "order_number": order.order_number,
        },
        line_items=[
            {
                "price_data": {
                    "currency": "eur",
                    "tax_behavior": "inclusive",
                    "unit_amount": order.price_eur_cents,
                    "product_data": {
                        "name": f"B2B-Datenbank {order.order_number}",
                        "description": description,
                    },
                },
                "quantity": 1,
            }
        ],
        success_url=success + "&session_id={CHECKOUT_SESSION_ID}",
        cancel_url=cancel,
        payment_intent_data={
            "metadata": {
                "order_type": "database_shop",
                "order_id": str(order.id),
            }
        },
    )
    order_id = order.id
    order = (await db.execute(select(DatabaseOrder).where(DatabaseOrder.id == order_id)
                             .with_for_update().execution_options(populate_existing=True))).scalar_one()
    if order.status != "pending_payment":
        raise AppError("Diese Bestellung wurde bereits bezahlt.", code="checkout_already_completed", status_code=409)
    if not order.checkout_request_json:
        proposed["expires_at"] = int(order.created_at.replace(tzinfo=timezone.utc).timestamp()) + 3600
        order.checkout_request_json = proposed
    payload = dict(order.checkout_request_json)
    session_id = order.stripe_session_id
    created_at = order.created_at
    await db.commit()
    try:
        if session_id:
            session = await asyncio.to_thread(stripe.checkout.Session.retrieve, session_id)
        else:
            if datetime.utcnow() - created_at >= timedelta(hours=23):
                raise AppError("Der Zahlungsversuch muss zunächst abgeglichen werden.",
                               code="checkout_reconciliation_required", status_code=409)
            session = await asyncio.to_thread(stripe.checkout.Session.create, **payload,
                                             idempotency_key=f"shop-order-{order_id}")
            order = (await db.execute(select(DatabaseOrder).where(DatabaseOrder.id == order_id)
                                     .with_for_update().execution_options(populate_existing=True))).scalar_one()
            order.stripe_session_id = session.id
            await db.commit()
    except stripe.error.StripeError as exc:
        raise AppError("Zahlung derzeit nicht verfügbar. Bitte denselben Warenkorb erneut versuchen.",
                       code="stripe_checkout_failed", status_code=502) from exc
    if session.get("status") == "expired":
        raise AppError("Checkout abgelaufen. Bitte einen neuen Zahlungsversuch starten.",
                       code="checkout_expired", status_code=409)
    if session.get("status") == "complete":
        await handle_database_shop_checkout(db, session)
        raise AppError("Checkout bereits abgeschlossen. Bitte die Bestellbestätigung prüfen.",
                       code="checkout_already_completed", status_code=409)
    if session.get("status") != "open" or not session.get("url"):
        raise AppError("Stripe Checkout konnte nicht geöffnet werden", status_code=502)
    log.info("Shop checkout %s %.2f EUR", order.order_number, price_eur)
    return order, session.url


async def handle_database_shop_checkout(db: AsyncSession, session: dict) -> None:
    meta = session.get("metadata") or {}
    if meta.get("order_type") != "database_shop":
        return
    order_id_raw = meta.get("order_id") or session.get("client_reference_id")
    if not order_id_raw:
        log.warning("Shop checkout ohne order_id: %s", session.get("id"))
        return
    # A completed Checkout can still be unpaid for delayed payment methods.
    if (session.get("mode") != "payment" or session.get("status") != "complete"
            or session.get("payment_status") != "paid"):
        return
    try:
        order_id = UUID(str(order_id_raw))
    except (ValueError, TypeError):
        raise AppError("Ungültige Bestellreferenz", status_code=400)
    order = (await db.execute(
        select(DatabaseOrder).where(DatabaseOrder.id == order_id).with_for_update()
    )).scalar_one_or_none()
    if not order:
        raise AppError("Bestellung nicht gefunden", status_code=404)
    if (not order.stripe_session_id or session.get("id") != order.stripe_session_id
            or session.get("currency") != "eur"
            or session.get("amount_total") != order.price_eur_cents
            or session.get("client_reference_id") != str(order.id)):
        raise AppError("Zahlung stimmt nicht mit der Bestellung überein", status_code=409)
    await mark_order_paid(db, order.id, order.stripe_session_id)
