"""Durable receipt first, then receipt delivery. Never mutates Stripe subscriptions."""
import hashlib
import json
from uuid import uuid4
from datetime import datetime, timedelta
from html import escape
from sqlalchemy import select, func, update
from sqlalchemy.exc import IntegrityError
from app.core.config import settings
from app.core.exceptions import AppError
from app.models.cancellation_request import CancellationRequest
from app.services.email_transport import send_email


def _digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def normalized_submission(body):
    payload = body.model_dump(mode='json', exclude={'request_id', 'website'})
    payload['email'] = payload['email'].strip().lower()
    return payload


def make_receipt(reference, payload, received_at):
    kind = 'ordentliche' if payload['cancellation_type'] == 'ordinary' else 'außerordentliche'
    desired = payload['requested_end_date'] or 'zum frühestmöglichen Zeitpunkt'
    return (f"LeadFactory – Bestätigung des Eingangs Ihrer Kündigungserklärung\nReferenz: {reference}\n"
            f"Eingegangen durch Betätigung von „jetzt kündigen“ am {received_at.isoformat()} UTC.\n\n"
            f"Name: {payload['full_name']}\nBestätigungsadresse: {payload['email']}\n"
            f"Vertragsbezeichnung: {payload['contract_reference']}\nArt: {kind} Kündigung\n"
            f"Von Ihnen gewünschter Beendigungszeitpunkt: {desired}\n"
            f"Kündigungsgrund: {payload.get('reason') or 'nicht angegeben'}\n\n"
            "Ihre Erklärung ist mit dem oben genannten Zeitpunkt beim Anbieter eingegangen. "
            "Die Zuordnung zum Vertrag und der sich daraus ergebende Beendigungszeitpunkt werden geprüft "
            "und gesondert bestätigt. Eine Rückfrage zur Zuordnung verschiebt diesen Eingangszeitpunkt nicht. "
            "Es ist keine weitere Anmeldung und keine zweite Erklärung erforderlich.\n"
            "Muster GmbH, Musterstraße 1, "
            "12345 Musterstadt, hello@example.com.\n")


async def _enforce_rate_limit(db, network_hash, email_hash, request_id, payload_hash):
    # Transaction-level locks make shared Postgres limits reliable across workers.
    if db.bind.dialect.name == 'postgresql':
        for value in sorted([network_hash, email_hash]):
            await db.execute(select(func.pg_advisory_xact_lock(int(value[:15], 16))))
    existing = await db.get(CancellationRequest, request_id, populate_existing=True)
    if existing:
        if existing.payload_hash != payload_hash:
            raise AppError('Dieser Übermittlungsversuch gehört zu anderen Angaben.', status_code=409)
        return existing
    since = datetime.utcnow()-timedelta(hours=1)
    for column, value, limit in ((CancellationRequest.network_hash, network_hash, 30),
                                 (CancellationRequest.email_hash, email_hash, 5)):
        count = await db.scalar(select(func.count()).select_from(CancellationRequest).where(
            column == value, CancellationRequest.received_at >= since))
        if count >= limit:
            raise AppError('Zu viele Eingaben. Bitte versuchen Sie es später erneut oder senden Sie Ihre Kündigung an hello@example.com.',
                           code='cancellation_rate_limited', status_code=429)


async def receive_cancellation(db, body, client_address):
    payload = normalized_submission(body)
    payload_hash = _digest(json.dumps(payload, sort_keys=True, ensure_ascii=False))
    existing = await db.get(CancellationRequest, body.request_id)
    if existing:
        if existing.payload_hash != payload_hash:
            raise AppError('Dieser Übermittlungsversuch gehört zu anderen Angaben. Bitte laden Sie das Formular neu.', status_code=409)
        return existing
    now = datetime.utcnow()
    # Never trust caller-controlled X-Forwarded-For; use ASGI server's resolved client.
    network_hash = _digest(f'cancellation:{now.date().isoformat()}:{client_address}')
    email_hash = _digest(payload['email'])
    locked_existing = await _enforce_rate_limit(db, network_hash, email_hash, body.request_id, payload_hash)
    if locked_existing:
        return locked_existing
    record = CancellationRequest(id=body.request_id, payload_hash=payload_hash, payload_json=payload,
        email_hash=email_hash, network_hash=network_hash, received_at=now,
        receipt_text=make_receipt(body.request_id, payload, now))
    db.add(record)
    try:
        await db.commit()  # Receipt survives provider failure or client disconnect.
    except IntegrityError:
        await db.rollback()
        record = await db.get(CancellationRequest, body.request_id)
        if not record or record.payload_hash != payload_hash:
            raise AppError('Übermittlungsversuch konnte nicht zugeordnet werden.', status_code=409)
    return record


async def send_cancellation_receipt(db, record_id, channel):
    if channel not in ('customer', 'operator', 'resolution'):
        raise ValueError('Invalid channel')
    if settings.email_dispatch_mode not in ('resend', 'ses') or not settings.email_from_default.strip():
        return False
    status = getattr(CancellationRequest, channel+'_email_status')
    started = channel+'_email_started_at'
    now = datetime.utcnow()
    claim = str(uuid4())
    claim_field = channel+'_email_claim'
    allowed = (CancellationRequest.handling_status == 'processed') if channel == 'resolution' else True
    result = await db.execute(update(CancellationRequest).where(
        CancellationRequest.id == record_id, status == 'pending', allowed
    ).values({channel+'_email_status': 'sending', started: now, claim_field: claim}).execution_options(synchronize_session=False))
    await db.commit()
    if result.rowcount != 1:
        return False
    record = await db.get(CancellationRequest, record_id, populate_existing=True)
    recipient = record.payload_json['email'] if channel in ('customer', 'resolution') else settings.billing_cancellation_admin_email.strip()
    if not recipient:
        await db.execute(update(CancellationRequest).where(CancellationRequest.id == record_id).values(
            {channel+'_email_status': 'pending', claim_field: None}))
        await db.commit()
        return False
    text = record.receipt_text
    if channel == 'resolution':
        resolution = record.resolution_json or {}
        text = ('LeadFactory – Bestätigung Ihrer Vertragsbeendigung\n'
                f"Bestätigter Beendigungszeitpunkt: {resolution['effective_end_date']}\n"
                'Ihre Kündigung wurde dem Vertrag zugeordnet und verarbeitet.\n\n' + text)
    if channel == 'operator':
        text = ('EINGEGANGENE KÜNDIGUNG – zeitnah zuordnen und bearbeiten. ' 
                'Keine automatische Stripe-Änderung erfolgt. Originaleingang bleibt maßgeblich.\n\n' + text)
    state = 'unknown'
    try:
        accepted, _ = await send_email(to_email=recipient, from_email=settings.email_from_default,
            from_name='LeadFactory', subject=f"{'Vertragsbeendigung' if channel == 'resolution' else 'Kündigungseingang'} LeadFactory {record_id}",
            body_text=text, body_html='<pre style="white-space:pre-wrap">'+escape(text)+'</pre>')
        if accepted:
            state = 'accepted'
    except Exception:
        pass  # Outcome uncertain; never blindly duplicate a receipt.
    await db.execute(update(CancellationRequest).where(
        CancellationRequest.id == record_id, status == 'sending', getattr(CancellationRequest, claim_field) == claim
    ).values({channel+'_email_status': state, claim_field: None}).execution_options(synchronize_session=False))
    await db.commit()
    return state == 'accepted'


def public_receipt(record):
    return {'reference': str(record.id), 'received_at': record.received_at.isoformat()+'Z',
            'receipt_text': record.receipt_text, 'email_status': record.customer_email_status,
            'handling_status': record.handling_status}
