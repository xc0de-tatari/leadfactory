"""Signed provider feedback must correlate to exactly one actual outbound message."""
from sqlalchemy import select, update
from app.models.lead import Lead
from app.models.email_queue import EmailOutbox, OutboxStatus, EmailCampaignEnrollment, EnrollmentStatus
from app.models.email_suppression import SuppressionReason
from app.services.campaign_performance_service import upsert_suppression
from app.services.resend_client import parse_from_header
from app.services.audit_service import write_audit


async def process_resend_feedback(db, event):
    event_type = event.get("type")
    if event_type not in {"email.bounced", "email.complained"}:
        return {"ok": True, "ignored": True}
    data = event.get("data") or {}
    provider_id = data.get("email_id")
    if not isinstance(provider_id, str) or not provider_id:
        raise ValueError("Feedback ohne Provider-Nachrichten-ID")
    rows = list((await db.execute(select(EmailOutbox).where(
        EmailOutbox.merge_snapshot["provider"].as_string() == "resend",
        EmailOutbox.merge_snapshot["provider_message_id"].as_string() == provider_id,
        EmailOutbox.status == OutboxStatus.SENT,
    ).limit(2))).scalars())
    # A webhook may beat the sending transaction: request retry, never guess by address.
    if len(rows) != 1:
        raise ValueError("Provider-Nachricht noch nicht eindeutig zugeordnet")
    row = rows[0]
    recipients = data.get("to") or []
    if not isinstance(recipients, list) or {parse_from_header(str(e)) for e in recipients} != {row.to_email.strip().lower()}:
        raise ValueError("Feedback-Empfänger stimmt nicht mit der gesendeten Nachricht überein")
    lead = await db.get(Lead, row.lead_id)
    if not lead or lead.tenant_id != row.tenant_id:
        raise ValueError("Feedback-Mandant ist nicht eindeutig")
    prior = (row.merge_snapshot or {}).get("provider_feedback") or []
    if event_type in prior:
        return {"ok": True, "duplicate": True}
    complaint = event_type == "email.complained"
    await upsert_suppression(db, tenant_id=row.tenant_id, email=row.to_email.strip().lower(),
        lead_id=row.lead_id, campaign_id=row.campaign_id,
        reason=SuppressionReason.MANUAL if complaint else SuppressionReason.BOUNCE,
        note="Verifizierte Provider-Spambeschwerde" if complaint else "Verifizierter Provider-Bounce")
    await db.execute(update(EmailOutbox).where(
        EmailOutbox.tenant_id == row.tenant_id, EmailOutbox.lead_id == row.lead_id,
        EmailOutbox.status == OutboxStatus.PENDING,
    ).values(status=OutboxStatus.CANCELLED, error_message="Provider-Bounce/Spambeschwerde"))
    await db.execute(update(EmailCampaignEnrollment).where(
        EmailCampaignEnrollment.tenant_id == row.tenant_id, EmailCampaignEnrollment.lead_id == row.lead_id,
        EmailCampaignEnrollment.status.in_([EnrollmentStatus.ACTIVE, EnrollmentStatus.PAUSED]),
    ).values(status=EnrollmentStatus.UNSUBSCRIBED if complaint else EnrollmentStatus.BOUNCED, next_send_at=None))
    row.merge_snapshot = {**(row.merge_snapshot or {}), "provider_feedback": [*prior, event_type]}
    await write_audit(db, tenant_id=row.tenant_id, action="email.provider_feedback", entity_type="lead",
        entity_id=str(row.lead_id), summary="Empfänger nach Provider-Rückmeldung gesperrt",
        meta={"type": event_type, "outbox_id": row.id, "provider_message_id": provider_id})
    await db.commit()
    return {"ok": True, "suppressed": True}
