"""Resend Inbound Webhook → Kampagnen-Antwort-Flow."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.campaign_reply import CampaignInboundUnmatched, CampaignLeadReply
from app.models.email_queue import EmailOutbox, OutboxStatus
from app.models.email_campaign import EmailSender
from app.models.lead import Lead
from app.services.campaign_reply_service import record_campaign_reply
from app.services.resend_client import get_received_email, parse_from_header, verify_webhook_signature

log = logging.getLogger("leadfactory.resend_inbound")


async def _resolve_from_outbox(
    db: AsyncSession, from_email: str, tenant_id: uuid.UUID, to_emails: List[str]
) -> Optional[Tuple[Lead, Optional[int]]]:
    """Correlate the prospect AND receiving sender mailbox within the resolved tenant."""
    norm = parse_from_header(from_email)
    row = await db.execute(
        select(EmailOutbox, Lead)
        .join(Lead, Lead.id == EmailOutbox.lead_id)
        .join(EmailSender, EmailSender.id == EmailOutbox.sender_id)
        .where(
            EmailOutbox.tenant_id == tenant_id,
            Lead.tenant_id == tenant_id,
            EmailSender.tenant_id == tenant_id,
            func.lower(EmailSender.from_email).in_([parse_from_header(raw) for raw in to_emails]),
            func.lower(EmailOutbox.to_email) == norm,
            EmailOutbox.status == OutboxStatus.SENT,
        )
        .order_by(EmailOutbox.sent_at.desc())
        .limit(1)
    )
    hit = row.first()
    if not hit:
        return None
    outbox, lead = hit
    return lead, outbox.campaign_id


async def _log_unmatched(
    db: AsyncSession,
    *,
    source_key: str,
    from_email: str,
    to_emails: List[str],
    subject: Optional[str],
    body_preview: Optional[str],
    body_text: Optional[str] = None,
    body_html: Optional[str] = None,
    received_at: Optional[datetime] = None,
    tenant_id: Optional[uuid.UUID] = None,
    payload: dict,
) -> None:
    from app.services.inbound_unmatched_service import infer_tenant_from_to_addresses

    if tenant_id is None:
        tenant_id = await infer_tenant_from_to_addresses(db, to_emails)
    existing = await db.execute(
        select(CampaignInboundUnmatched).where(
            CampaignInboundUnmatched.source_key == source_key
        )
    )
    if existing.scalar_one_or_none():
        return
    db.add(
        CampaignInboundUnmatched(
            tenant_id=tenant_id,
            source_key=source_key,
            from_email=from_email,
            to_emails=to_emails,
            subject=subject,
            body_preview=body_preview,
            body_text=body_text,
            body_html=body_html,
            received_at=received_at,
            payload=payload,
        )
    )
    await db.commit()
    log.warning(
        "Inbound ohne Lead-Zuordnung from=%s subject=%s (gespeichert unter unmatched #%s)",
        from_email,
        subject,
        source_key,
    )


async def process_resend_email_received(
    db: AsyncSession,
    event: Dict[str, Any],
) -> dict:
    """Verarbeitet Resend `email.received` — idempotent, kein Doppel-Spam."""
    data = event.get("data") or {}
    email_id = data.get("email_id") or data.get("id")
    if not email_id:
        raise ValueError("Resend-Event ohne email_id")

    source_key = f"resend:{email_id}"
    dup = await db.execute(
        select(CampaignLeadReply.id).where(CampaignLeadReply.source_key == source_key).limit(1)
    )
    if dup.scalar_one_or_none():
        return {"ok": True, "duplicate": True, "message": "Bereits verarbeitet"}

    from_raw = data.get("from") or ""
    from_email = parse_from_header(from_raw)
    to_list = [str(t) for t in (data.get("to") or [])]
    subject = data.get("subject")
    message_id = data.get("message_id")
    received_at_raw = data.get("created_at") or event.get("created_at")
    received_at = None
    if received_at_raw:
        try:
            received_at = datetime.fromisoformat(
                str(received_at_raw).replace("Z", "+00:00")
            ).replace(tzinfo=None)
        except ValueError:
            received_at = None

    body_text: Optional[str] = None
    body_html: Optional[str] = None
    if settings.resend_api_key:
        try:
            full = await get_received_email(email_id)
            body_text = full.get("text") or full.get("body")
            body_html = full.get("html")
            headers = full.get("headers") or {}
            if isinstance(headers, dict) and not message_id:
                mid = headers.get("Message-ID") or headers.get("message-id")
                if isinstance(mid, list) and mid:
                    message_id = mid[0]
                elif isinstance(mid, str):
                    message_id = mid
        except Exception as exc:
            log.exception("Resend receiving.get failed for %s", email_id)
            body_text = f"(Inhalt konnte nicht geladen werden: {exc})"

    from app.services.inbound_unmatched_service import infer_tenant_from_to_addresses
    tenant_id = await infer_tenant_from_to_addresses(db, to_list)
    resolved = await _resolve_from_outbox(db, from_email, tenant_id, to_list) if tenant_id else None
    lead_id: Optional[int] = None
    campaign_id: Optional[int] = None
    if resolved:
        lead, campaign_id = resolved
        lead_id = lead.id
    # No cross-tenant/from-address fallback: unknown correlation is quarantined.

    if not tenant_id or not lead_id:
        preview = (body_text or subject or "")[:500]
        from app.services.inbound_unmatched_service import infer_tenant_from_to_addresses

        tid_hint = await infer_tenant_from_to_addresses(db, to_list)
        await _log_unmatched(
            db,
            source_key=source_key,
            from_email=from_email,
            to_emails=to_list,
            subject=subject,
            body_preview=preview,
            body_text=body_text,
            body_html=body_html,
            received_at=received_at,
            tenant_id=tid_hint,
            payload={"event": event, "email_id": email_id},
        )
        return {
            "ok": True,
            "matched": False,
            "message": "Gespeichert als unmatched — Lead manuell zuordnen",
            "source_key": source_key,
        }

    result = await record_campaign_reply(
        db,
        tenant_id=tenant_id,
        from_email=from_email,
        subject=subject,
        body_text=body_text,
        body_html=body_html,
        lead_id=lead_id,
        campaign_id=campaign_id,
        received_at=received_at,
        source_key=source_key,
        message_id=message_id,
    )
    result["matched"] = True
    result["source_key"] = source_key
    return result


def verify_resend_webhook_request(
    payload: bytes,
    headers: Dict[str, str],
) -> bool:
    secret = settings.resend_webhook_secret
    if not secret:
        log.warning("RESEND_WEBHOOK_SECRET fehlt — Webhook abgewiesen")
        return False
    return verify_webhook_signature(
        payload,
        svix_id=headers.get("svix-id") or headers.get("Svix-Id") or "",
        svix_timestamp=headers.get("svix-timestamp") or headers.get("Svix-Timestamp") or "",
        svix_signature=headers.get("svix-signature") or headers.get("Svix-Signature") or "",
        secret=secret,
    )
