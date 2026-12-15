"""Fail-closed marketing eligibility; lead provenance/legal-basis text is not permission."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, or_, select

from app.models.email_suppression import EmailSuppression
from app.models.lead import LeadStatus
from app.services.outreach_rules_service import email_matches_blacklist_rules, get_classifiers_for_tenant


def _timestamp(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.astimezone(timezone.utc) if parsed.tzinfo else None
    except ValueError:
        return None


def marketing_permission_error(lead, tenant_id, email, *, now=None):
    """Validate customer-recorded evidence, not independently certify its legal validity."""
    if not lead or lead.tenant_id != tenant_id:
        return "Empfänger gehört nicht zum Mandanten"
    if lead.archived_at or lead.status in {
        LeadStatus.WAITING, LeadStatus.DO_NOT_CONTACT, LeadStatus.REJECTED, LeadStatus.CONVERTED
    }:
        return "Empfänger ist für Kampagnen gesperrt"
    normalized = (email or "").strip().lower()
    if not normalized or normalized != (lead.contact_email or lead.email or "").strip().lower():
        return "Empfängeradresse fehlt oder wurde geändert"
    fields = lead.custom_fields if isinstance(lead.custom_fields, dict) else {}
    permission = fields.get("email_marketing_permission")
    if not isinstance(permission, dict):
        return "Dokumentierte E-Mail-Marketing-Einwilligung fehlt"
    now = now or datetime.now(timezone.utc)
    granted = _timestamp(permission.get("granted_at"))
    evidence = permission.get("evidence_reference")
    if (
        permission.get("status") != "granted"
        or permission.get("channel") != "email_marketing"
        or permission.get("tenant_id") != str(tenant_id)
        or str(permission.get("email", "")).strip().lower() != normalized
        or not granted or granted > now
        or not isinstance(evidence, str) or not evidence.strip()
        or permission.get("revoked_at") is not None
    ):
        return "E-Mail-Marketing-Einwilligung unvollständig oder widerrufen"
    if permission.get("expires_at") is not None:
        expires = _timestamp(permission["expires_at"])
        if not expires or expires <= now:
            return "E-Mail-Marketing-Einwilligung abgelaufen"
    return None


async def recipient_send_error(db, lead, tenant_id, email):
    error = marketing_permission_error(lead, tenant_id, email)
    if error:
        return error
    suppressed = await db.execute(
        select(EmailSuppression.id).where(
            EmailSuppression.tenant_id == tenant_id,
            or_(
                func.lower(func.trim(EmailSuppression.email)) == email.strip().lower(),
                EmailSuppression.lead_id == lead.id,
            ),
        ).limit(1)
    )
    if suppressed.scalar_one_or_none() is not None:
        return "Empfänger steht auf der Sperrliste (Abmeldung/Bounce/Sperre)"
    _, _, bl_email, bl_domain = await get_classifiers_for_tenant(db, tenant_id)
    if email_matches_blacklist_rules(email, bl_email=bl_email, bl_domain=bl_domain):
        return "Empfänger durch Outreach-Regel gesperrt"
    return None
