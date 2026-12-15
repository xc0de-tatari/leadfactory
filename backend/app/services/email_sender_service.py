"""Recheck actual tenant/domain ownership at send time, not only account creation."""
import idna
from sqlalchemy import select
from app.core.config import settings
from app.models.email_domain import EmailSendingDomain, DomainVerificationStatus


def _canonical_domain(value):
    try:
        return idna.encode(value.strip().rstrip('.').lower(), uts46=True).decode('ascii')
    except (idna.IDNAError, AttributeError, UnicodeError):
        return None


async def sender_send_error(db, sender, tenant_id):
    if not sender or sender.tenant_id != tenant_id or not sender.is_active:
        return "Kein aktiver Absender für diesen Workspace"
    if settings.email_dispatch_mode.lower() == "dry_run":
        return None
    address = (sender.from_email or '').strip()
    if address.count('@') != 1:
        return "Ungültige Absenderadresse"
    host = _canonical_domain(address.rsplit('@', 1)[1])
    if not host:
        return "Ungültige Absenderdomain"
    # Normalize IDNA in Python because database LOWER differs for Unicode by engine.
    # Never inherit a parent's verification for an arbitrary subdomain.
    rows = list((await db.execute(select(EmailSendingDomain))).scalars())
    matches = [row for row in rows if _canonical_domain(row.domain) == host]
    if len(matches) != 1 or matches[0].tenant_id != tenant_id:
        return "Absenderdomain ist diesem Workspace nicht eindeutig zugeordnet"
    domain = matches[0]
    if domain.status != DomainVerificationStatus.VERIFIED:
        return "Absenderdomain ist nicht verifiziert"
    if settings.email_dispatch_mode.lower() == "resend" and not domain.resend_domain_id:
        return "Verifizierte Resend-Domain-ID fehlt"
    if domain.resend_domain_id and any(
        other.resend_domain_id == domain.resend_domain_id and other.tenant_id != tenant_id
        for other in rows
    ):
        return "Provider-Domain ist mehreren Workspaces zugeordnet"
    return None
