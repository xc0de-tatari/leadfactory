"""Audited customer evidence and signed, tenant/address-scoped unsubscribe links."""
import base64
import hashlib
import hmac
import html
import json
import uuid
from datetime import datetime, timezone
from urllib.parse import urlparse

from sqlalchemy import select, update
from app.core.config import settings
from app.models.lead import Lead
from app.models.email_queue import EmailOutbox, OutboxStatus, EmailCampaignEnrollment, EnrollmentStatus
from app.models.email_suppression import EmailSuppression, SuppressionReason
from app.services.audit_service import write_audit


def _signing_secret():
    secret = settings.email_unsubscribe_secret
    if len(secret) < 32:
        raise ValueError("Abmeldelinks nicht konfiguriert: EMAIL_UNSUBSCRIBE_SECRET mit mindestens 32 Zeichen setzen")
    return secret.encode()


def unsubscribe_token(tenant_id, lead_id, email):
    payload = base64.urlsafe_b64encode(json.dumps(
        {"tenant": str(tenant_id), "lead": lead_id, "email": email.strip().lower()},
        sort_keys=True, separators=(",", ":")
    ).encode()).decode().rstrip("=")
    signature = hmac.new(_signing_secret(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{signature}"


def decode_unsubscribe_token(token):
    if len(token) > 2048:
        raise ValueError("Ungültiger Abmeldelink")
    try:
        payload, signature = token.split(".")
        expected = hmac.new(_signing_secret(), payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature):
            raise ValueError()
        data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        return uuid.UUID(data["tenant"]), int(data["lead"]), str(data["email"])
    except (ValueError, KeyError, TypeError, UnicodeError) as exc:
        raise ValueError("Ungültiger Abmeldelink") from exc


def with_unsubscribe_footer(tenant_id, lead_id, email, body_html, body_text):
    base = settings.email_public_api_url.rstrip("/")
    parsed = urlparse(base)
    if parsed.scheme != "https" or not parsed.netloc or parsed.query or parsed.fragment or parsed.username:
        raise ValueError("Abmeldelinks benötigen EMAIL_PUBLIC_API_URL mit öffentlicher HTTPS-Backend-Adresse")
    token = unsubscribe_token(tenant_id, lead_id, email)
    url = f"{base}/api/email-permissions/unsubscribe?token={token}"
    footer = f'<p style="font-size:12px">Keine weiteren Marketing-E-Mails? <a href="{html.escape(url, quote=True)}">Hier abmelden</a>.</p>'
    return (body_html or "") + footer, (body_text or "") + f"\n\nMarketing-E-Mails abmelden: {url}\n"


async def record_permission(db, lead, *, status, evidence_reference, granted_at=None, actor_id=None, actor_source=None):
    await db.refresh(lead, with_for_update=True)
    email = (lead.contact_email or lead.email or "").strip().lower()
    if not email:
        raise ValueError("Empfänger hat keine E-Mail-Adresse")
    now = datetime.now(timezone.utc)
    if status == "granted" and (not granted_at or not granted_at.tzinfo or granted_at > now):
        raise ValueError("Einwilligungszeitpunkt muss mit Zeitzone angegeben werden und darf nicht in der Zukunft liegen")
    old = (lead.custom_fields or {}).get("email_marketing_permission")
    if not isinstance(old, dict):
        old = None
    permission = {
        "status": status, "channel": "email_marketing", "tenant_id": str(lead.tenant_id),
        "email": email, "granted_at": granted_at.isoformat() if granted_at else (old or {}).get("granted_at"),
        "evidence_reference": evidence_reference.strip(),
        "revoked_at": now.isoformat() if status == "revoked" else None,
        "recorded_at": now.isoformat(), "recorded_by": str(actor_id) if actor_id else (actor_source or "local-development"),
    }
    lead.custom_fields = {**(lead.custom_fields or {}), "email_marketing_permission": permission}
    await write_audit(db, tenant_id=lead.tenant_id, user_id=actor_id,
                      action=f"email_permission.{status}", entity_type="lead", entity_id=str(lead.id),
                      summary="E-Mail-Marketing-Nachweis dokumentiert" if status == "granted" else "E-Mail-Marketing widerrufen",
                      meta={"before": old, "after": permission})
    if status == "revoked":
        await suppress_recipient(db, lead.tenant_id, lead.id, email)
    return permission


async def suppress_recipient(db, tenant_id, lead_id, email):
    existing = (await db.execute(select(EmailSuppression).where(
        EmailSuppression.tenant_id == tenant_id, EmailSuppression.email == email
    ).limit(1))).scalar_one_or_none()
    if not existing:
        db.add(EmailSuppression(tenant_id=tenant_id, lead_id=lead_id, email=email,
                               reason=SuppressionReason.UNSUBSCRIBE, note="Marketing-Einwilligung widerrufen"))
    await db.execute(update(EmailOutbox).where(
        EmailOutbox.tenant_id == tenant_id, EmailOutbox.lead_id == lead_id,
        EmailOutbox.status == OutboxStatus.PENDING,
    ).values(status=OutboxStatus.CANCELLED, error_message="Marketing-Einwilligung widerrufen"))
    await db.execute(update(EmailCampaignEnrollment).where(
        EmailCampaignEnrollment.tenant_id == tenant_id, EmailCampaignEnrollment.lead_id == lead_id,
        EmailCampaignEnrollment.status == EnrollmentStatus.ACTIVE,
    ).values(status=EnrollmentStatus.UNSUBSCRIBED, next_send_at=None))


async def apply_unsubscribe(db, token):
    tenant_id, lead_id, email = decode_unsubscribe_token(token)
    lead = (await db.execute(select(Lead).where(Lead.id == lead_id, Lead.tenant_id == tenant_id))).scalar_one_or_none()
    if not lead:
        return
    # A historical link always suppresses its original recipient, never authorizes a new address.
    await suppress_recipient(db, tenant_id, lead_id, email)
    current = (lead.contact_email or lead.email or "").strip().lower()
    if current == email:
        await record_permission(db, lead, status="revoked", evidence_reference="signed-unsubscribe-link", actor_source="signed-recipient-link")
    else:
        await write_audit(db, tenant_id=tenant_id, action="email_permission.unsubscribe", entity_type="lead",
                          entity_id=str(lead_id), summary="Historische Empfängeradresse abgemeldet", meta={"email": email})
    await db.commit()
