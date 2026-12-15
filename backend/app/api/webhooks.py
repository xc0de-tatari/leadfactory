"""Externe Webhooks (ohne Tenant-Header) — z. B. Resend Inbound."""

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.resend_domain_webhook_service import process_resend_domain_webhook
from app.services.resend_inbound_service import (
    process_resend_email_received,
    verify_resend_webhook_request,
)

log = logging.getLogger("leadfactory.webhooks")

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])


def _parse_resend_webhook(request: Request, raw: bytes) -> dict:
    headers = {k.lower(): v for k, v in request.headers.items()}
    if not verify_resend_webhook_request(
        raw,
        {
            "svix-id": headers.get("svix-id", ""),
            "svix-timestamp": headers.get("svix-timestamp", ""),
            "svix-signature": headers.get("svix-signature", ""),
        },
    ):
        raise HTTPException(401, "Ungültige Webhook-Signatur")
    try:
        return json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw)
    except Exception as exc:
        raise HTTPException(400, "Ungültiges JSON") from exc


@router.post("/resend/inbound")
async def resend_inbound_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    """
    Resend-Webhooks (ein Endpoint für mehrere Events).
    Events: email.received, domain.updated, domain.created
    URL: https://<host>/api/webhooks/resend/inbound
    """
    raw = await request.body()
    event = _parse_resend_webhook(request, raw)
    event_type = event.get("type") or ""

    if event_type in ("domain.updated", "domain.created"):
        return await process_resend_domain_webhook(db, event)

    if event_type in ("email.bounced", "email.complained"):
        from app.services.resend_feedback_service import process_resend_feedback
        try:
            return await process_resend_feedback(db, event)
        except ValueError as exc:
            # Resend retries non-2xx; delivery metadata may still be committing.
            raise HTTPException(503, str(exc)) from exc

    if event_type != "email.received":
        return {"ok": True, "ignored": True, "type": event_type}

    try:
        result = await process_resend_email_received(db, event)
    except ValueError as exc:
        log.warning("Resend inbound: %s", exc)
        raise HTTPException(400, str(exc)) from exc
    except Exception:
        log.exception("Resend inbound processing failed")
        raise HTTPException(500, "Verarbeitung fehlgeschlagen")

    return result


@router.post("/stripe")
async def stripe_billing_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    """Stripe Checkout abgeschlossen → Plan aktivieren + Bonus-Credits."""
    from app.core.config import settings

    secret = settings.stripe_webhook_secret.strip()
    if not secret:
        raise HTTPException(503, "Stripe Webhook nicht konfiguriert")

    import stripe

    stripe.api_key = settings.stripe_secret_key
    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")
    try:
        event = stripe.Webhook.construct_event(payload, sig, secret)
    except ValueError as exc:
        raise HTTPException(400, "Ungültiges Stripe-Event") from exc
    except stripe.error.SignatureVerificationError as exc:
        raise HTTPException(401, "Ungültige Stripe-Signatur") from exc

    if event["type"] in ("checkout.session.completed", "checkout.session.async_payment_succeeded"):
        from app.services.billing_stripe_service import handle_checkout_completed

        await handle_checkout_completed(db, event["data"]["object"])
    elif event["type"] in ("customer.subscription.updated", "customer.subscription.deleted",
                            "invoice.paid", "invoice.payment_failed"):
        from app.services.billing_stripe_service import sync_subscription_event
        await sync_subscription_event(db, event["type"], event["data"]["object"])
    return {"received": True}
