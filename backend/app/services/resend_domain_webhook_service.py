"""Resend Domain-Webhooks — Status ohne manuelles Polling in der UI."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.email_domain import DomainVerificationStatus, EmailSendingDomain
from app.services.resend_client import _map_status

log = logging.getLogger("leadfactory.resend.domain")


def _to_domain_status(resend_status: str) -> DomainVerificationStatus:
    mapped = _map_status(resend_status)
    try:
        return DomainVerificationStatus(mapped)
    except ValueError:
        return DomainVerificationStatus.PENDING


async def apply_resend_domain_event(
    db: AsyncSession,
    *,
    resend_domain_id: str,
    domain_name: Optional[str] = None,
    status: Optional[str] = None,
    records: Optional[List[dict]] = None,
) -> Optional[EmailSendingDomain]:
    """Aktualisiert lokale Domain-Zeile anhand Resend-Webhook oder API-Daten."""
    if not resend_domain_id:
        return None

    result = await db.execute(
        select(EmailSendingDomain).where(
            EmailSendingDomain.resend_domain_id == resend_domain_id
        )
    )
    matches = list(result.scalars().all())
    if len(matches) > 1:
        log.error("Ambiguous domain ownership: ignoring webhook")
        return None
    row = matches[0] if matches else None

    if not row:
        return None

    if status:
        row.status = _to_domain_status(status)
    if records is not None:
        row.dns_records = records

    await db.commit()
    await db.refresh(row)
    return row


async def process_resend_domain_webhook(
    db: AsyncSession, event: Dict[str, Any]
) -> Dict[str, Any]:
    event_type = event.get("type") or ""
    if event_type not in ("domain.updated", "domain.created"):
        return {"ok": True, "ignored": True, "type": event_type}

    data = event.get("data") or {}
    resend_id = data.get("id")
    if not resend_id:
        return {"ok": False, "error": "missing domain id"}

    row = await apply_resend_domain_event(
        db,
        resend_domain_id=str(resend_id),
        domain_name=data.get("name"),
        status=data.get("status"),
        records=data.get("records"),
    )
    if not row:
        log.info("Resend domain webhook: no local row for resend_id=%s", resend_id)
        return {"ok": True, "matched": False, "resend_domain_id": resend_id}

    log.info(
        "Resend domain webhook: %s → %s (%s)",
        event_type,
        row.domain,
        row.status.value,
    )
    return {
        "ok": True,
        "matched": True,
        "domain_id": row.id,
        "domain": row.domain,
        "status": row.status.value,
    }
