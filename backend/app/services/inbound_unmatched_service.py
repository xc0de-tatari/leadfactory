"""Nicht zugeordnete Inbound-Mails — Admin-Zuordnung."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Optional

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.tenant import require_lead
from app.models.campaign_reply import CampaignInboundUnmatched
from app.models.email_campaign import EmailSender
from app.services.campaign_reply_service import record_campaign_reply
from app.services.resend_client import get_received_email, parse_from_header


async def infer_tenant_from_to_addresses(
    db: AsyncSession, to_emails: List[str]
) -> Optional[uuid.UUID]:
    """Resolve exact receiving mailboxes; ambiguous/unowned mail stays quarantined."""
    addresses = {parse_from_header(raw) for raw in to_emails}
    addresses = {address for address in addresses if "@" in address}
    if not addresses:
        return None
    rows = await db.execute(
        select(EmailSender.tenant_id).where(
            func.lower(EmailSender.from_email).in_(addresses)
        ).distinct()
    )
    tenants = set(rows.scalars().all())
    return next(iter(tenants)) if len(tenants) == 1 else None


def _resend_email_id_from_source(source_key: str) -> Optional[str]:
    if source_key.startswith("resend:"):
        return source_key[7:]
    return None


async def list_unmatched(
    db: AsyncSession, tenant_id: uuid.UUID, *, limit: int = 50
) -> List[dict]:
    result = await db.execute(
        select(CampaignInboundUnmatched)
        .where(
            CampaignInboundUnmatched.tenant_id == tenant_id
        )
        .order_by(CampaignInboundUnmatched.created_at.desc())
        .limit(limit)
    )
    rows = list(result.scalars().all())
    out: List[dict] = []
    for r in rows:
        out.append(
            {
                "id": r.id,
                "from_email": r.from_email,
                "to_emails": list(r.to_emails or []),
                "subject": r.subject,
                "body_preview": r.body_preview,
                "body_text": r.body_text,
                "source_key": r.source_key,
                "received_at": r.received_at or r.created_at,
                "created_at": r.created_at,
            }
        )
    return out


async def count_unmatched(db: AsyncSession, tenant_id: uuid.UUID) -> int:
    from sqlalchemy import func

    n = await db.scalar(
        select(func.count())
        .select_from(CampaignInboundUnmatched)
        .where(
            CampaignInboundUnmatched.tenant_id == tenant_id
        )
    )
    return int(n or 0)


async def _load_unmatched_for_tenant(
    db: AsyncSession, unmatched_id: int, tenant_id: uuid.UUID
) -> Optional[CampaignInboundUnmatched]:
    row = await db.get(CampaignInboundUnmatched, unmatched_id)
    if not row:
        return None
    if row.tenant_id != tenant_id:
        return None
    return row


async def _resolve_body(row: CampaignInboundUnmatched) -> tuple[Optional[str], Optional[str]]:
    body_text = row.body_text
    body_html = row.body_html
    if body_text or body_html:
        return body_text, body_html
    email_id = _resend_email_id_from_source(row.source_key)
    if email_id and settings.resend_api_key:
        try:
            full = await get_received_email(email_id)
            body_text = full.get("text") or full.get("body")
            body_html = full.get("html")
        except Exception:
            body_text = row.body_preview
    return body_text, body_html


async def assign_unmatched_to_lead(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    unmatched_id: int,
    lead_id: int,
    campaign_id: Optional[int] = None,
) -> dict:
    row = await _load_unmatched_for_tenant(db, unmatched_id, tenant_id)
    if not row:
        raise ValueError("Eintrag nicht gefunden")

    lead = await require_lead(db, lead_id, tenant_id)
    body_text, body_html = await _resolve_body(row)

    result = await record_campaign_reply(
        db,
        tenant_id=tenant_id,
        from_email=row.from_email,
        subject=row.subject,
        body_text=body_text,
        body_html=body_html,
        lead_id=lead.id,
        campaign_id=campaign_id,
        received_at=row.received_at,
        source_key=row.source_key,
    )

    await db.execute(
        delete(CampaignInboundUnmatched).where(CampaignInboundUnmatched.id == unmatched_id)
    )
    await db.commit()

    return {
        "ok": True,
        "lead_id": lead.id,
        "reply_id": result["reply_id"],
        "company_name": lead.company_name,
        "message": result.get("message") or "Lead zugeordnet — Sales Hub → Gewartet",
        "moved_to_waiting": result.get("moved_to_waiting", False),
    }


async def dismiss_unmatched(
    db: AsyncSession, tenant_id: uuid.UUID, unmatched_id: int
) -> bool:
    row = await _load_unmatched_for_tenant(db, unmatched_id, tenant_id)
    if not row:
        return False
    await db.execute(
        delete(CampaignInboundUnmatched).where(CampaignInboundUnmatched.id == unmatched_id)
    )
    await db.commit()
    return True
