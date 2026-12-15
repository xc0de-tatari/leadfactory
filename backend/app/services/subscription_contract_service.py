"""Versioned SaaS declarations, production readiness gate and durable confirmation."""
from datetime import datetime, timezone, timedelta
from uuid import uuid4
import hashlib
from html import escape
from pathlib import Path
from urllib.parse import urlparse
from sqlalchemy import select, update
from app.billing.plans import plan_for_public
from app.core.config import settings
from app.core.exceptions import AppError
from app.models.subscription_contract import SubscriptionContract
from app.services.email_transport import send_email

TERMS_VERSION = '2026-10-04-subscription-v1'
DECLARATIONS = {
    'terms_accepted': 'Ich akzeptiere die Abonnementbedingungen und habe die Widerrufsbelehrung für die Software-Dienstleistung gelesen.',
    'early_service_requested': 'Ich verlange ausdrücklich, dass die Software-Dienstleistung vor Ablauf der vierzehntägigen Widerrufsfrist beginnt. Mein Widerrufsrecht erlischt nicht allein durch den Nutzungsbeginn; bei einem Widerruf kann unter den gesetzlichen Voraussetzungen anteiliger Wertersatz anfallen.',
}


def production_contract_ready():
    cancellation = urlparse(settings.billing_cancellation_url)
    mail_credentials = (bool(settings.resend_api_key) if settings.email_dispatch_mode == 'resend'
                        else bool(settings.aws_access_key_id and settings.aws_secret_access_key))
    return bool(settings.billing_subscription_contracts_approved
                and settings.billing_subscription_approved_version == TERMS_VERSION
                and mail_credentials
                and settings.billing_cancellation_admin_email.strip()
                and cancellation.scheme == 'https' and cancellation.netloc
                and settings.email_dispatch_mode in ('resend', 'ses')
                and settings.email_from_default.strip())


def require_contract_readiness():
    if settings.deploy_env == 'production' and not production_contract_ready():
        raise AppError('Neue Abonnements sind derzeit noch nicht buchbar. Bitte kontaktieren Sie den Anbieter.',
                       code='subscription_contract_not_ready', status_code=503)


def contract_public():
    return dict(version=TERMS_VERSION, text=Path(__file__).with_name('subscription_terms.txt').read_text(),
                declarations=DECLARATIONS, cancellation_url=settings.billing_cancellation_url or None,
                checkout_available=settings.deploy_env != 'production' or production_contract_ready(),
                provider_approved=bool(settings.billing_subscription_contracts_approved and settings.billing_subscription_approved_version == TERMS_VERSION))


def acceptance_snapshot(*, plan_slug, terms_version, terms_accepted, early_service_requested, actor_user_id=None):
    if terms_version != TERMS_VERSION or terms_accepted is not True or early_service_requested is not True:
        raise AppError('Bitte bestätigen Sie die aktuellen Abonnementbedingungen und den vorzeitigen Leistungsbeginn.',
                       code='subscription_consent_required', status_code=422)
    public = contract_public()
    text = public['text']
    return dict(version=TERMS_VERSION, accepted_at=datetime.now(timezone.utc).isoformat(),
                actor_user_id=str(actor_user_id) if actor_user_id else None,
                terms_text=text, terms_sha256=hashlib.sha256(text.encode()).hexdigest(),
                plan=plan_for_public(plan_slug), currency='eur', price_basis='gross',
                cancellation_url=public['cancellation_url'],
                declarations={key: {'accepted': True, 'text': value} for key, value in DECLARATIONS.items()})


def contract_confirmation_text(record):
    evidence = record.evidence_json
    plan = evidence['plan']
    statements = '\n'.join(value['text'] for value in evidence['declarations'].values())
    return (f"LeadFactory – Vertragsbestätigung {record.id}\n"
            f"Vertragsschluss: {record.confirmed_at.isoformat()} UTC\n"
            f"Paket: {plan['label']}\nMonatlicher Gesamtpreis: {plan['price_eur_month']} EUR inkl. MwSt.\n"
            f"Monatlich: {plan['discover_per_month']} Discover, {plan['mails_per_month']} E-Mails, "
            f"bis zu {plan['max_users']} Nutzer.\n"
            f"Einmalige Startboni laut Angebot: {plan['welcome_bonus_discover']} Discover, {plan['welcome_bonus_mails']} E-Mails.\n"
            f"Ihre Erklärungen vom {evidence['accepted_at']}:\n{statements}\n\n"
            f"Kündigungsweg: {evidence.get('cancellation_url') or 'hello@example.com'}\n\n"
            + evidence['terms_text'])


async def confirm_contract_before_activation(db, session):
    attempt_id = (session.get('metadata') or {}).get('checkout_attempt_id')
    if not attempt_id:
        if settings.deploy_env == 'production':
            raise AppError('Vertragsnachweis fehlt; Freischaltung erfordert Prüfung.', code='subscription_contract_missing', status_code=409)
        return
    record = (await db.execute(select(SubscriptionContract).where(
        SubscriptionContract.checkout_attempt_id == attempt_id).with_for_update().execution_options(populate_existing=True))).scalar_one_or_none()
    if not record:
        if settings.deploy_env == 'production':
            raise AppError('Vertragsnachweis fehlt; Freischaltung erfordert Prüfung.', code='subscription_contract_missing', status_code=409)
        return
    if record.confirmation_sent_at and record.confirmation_status == 'accepted':
        return
    if record.confirmation_status in ('sending', 'unknown'):
        if record.confirmation_status == 'sending' and record.confirmation_attempt_started_at and datetime.utcnow() - record.confirmation_attempt_started_at >= timedelta(minutes=5):
            record.confirmation_status = 'unknown'
            record.confirmation_error = 'Versandausgang nach Unterbrechung unbekannt; vor Wiederholung beim Versanddienst abgleichen.'
            await db.commit()
        raise AppError('Der Versand Ihrer Vertragsbestätigung wird geprüft. Bitte keinen weiteren Kauf starten.',
                       code='subscription_confirmation_reconciliation', status_code=503)
    if settings.email_dispatch_mode not in ('resend', 'ses'):
        raise AppError('Die Vertragsbestätigung kann derzeit nicht versandt werden.',
                       code='subscription_confirmation_pending', status_code=503)
    email = (session.get('customer_details') or {}).get('email') or session.get('customer_email')
    if not email:
        raise AppError('Bestätigungsadresse fehlt; Zahlung wird geprüft.', code='subscription_confirmation_pending', status_code=503)
    record.stripe_session_id = session.get('id')
    record.stripe_subscription_id = session.get('subscription')
    record.confirmation_email = email
    if not record.confirmed_at:
        record.confirmed_at = datetime.utcnow()
    text = contract_confirmation_text(record)
    record_id = record.id
    claim = str(uuid4())
    reserved = await db.execute(update(SubscriptionContract).where(
        SubscriptionContract.id == record_id,
        SubscriptionContract.confirmation_status.in_(['pending', 'failed'])
    ).values(confirmation_status='sending', confirmation_claim=claim,
             confirmation_attempt_started_at=datetime.utcnow(),
             confirmation_attempts=SubscriptionContract.confirmation_attempts + 1)
      .execution_options(synchronize_session=False))
    await db.commit()
    if reserved.rowcount != 1:
        raise AppError('Vertragsbestätigung wird bereits verarbeitet.', code='subscription_confirmation_pending', status_code=503)
    state, error = 'accepted', None
    try:
        sent, _ = await send_email(to_email=email, from_email=settings.email_from_default,
                                  from_name='LeadFactory', subject=f'Ihre LeadFactory Abonnement-Vertragsbestätigung {record_id}',
                                  body_text=text, body_html='<pre style="white-space:pre-wrap">'+escape(text)+'</pre>')
    except Exception:
        state, error = 'unknown', 'Versandausgang unklar; vor Wiederholung beim Versanddienst abgleichen.'
    else:
        if not sent:
            # The transport's boolean cannot distinguish provider rejection from an
            # SES timeout after acceptance. Never blindly resend an ambiguous outcome.
            state, error = 'unknown', 'Keine gesicherte Versandannahme; beim Versanddienst abgleichen.'
    await db.execute(update(SubscriptionContract).where(
        SubscriptionContract.id == record_id, SubscriptionContract.confirmation_claim == claim
    ).values(confirmation_status=state, confirmation_error=error, confirmation_claim=None,
             confirmation_sent_at=datetime.utcnow() if state == 'accepted' else None)
      .execution_options(synchronize_session=False))
    await db.commit()
    await db.refresh(record)
    if state != 'accepted':
        raise AppError('Der Versand Ihrer Vertragsbestätigung wird geprüft. Bitte keinen weiteren Kauf starten.',
                       code='subscription_confirmation_reconciliation', status_code=503)
