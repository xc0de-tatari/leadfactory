"""Tenant/Kampagnen: Blacklist-Empfehlungen, Auto-Reply, Regeln."""

from __future__ import annotations

import uuid
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.email_campaign import EmailCampaign
from app.models.email_queue import (
    EmailCampaignEnrollment,
    EmailOutbox,
    EnrollmentStatus,
    OutboxStatus,
)
from app.models.lead import Lead, LeadStatus
from app.services.campaign_performance_service import (
    _classify_error,
    _recipient_email,
    _suppressed_emails,
    load_campaign,
    manual_blacklist_lead,
    scan_campaign_signals,
)

INTELLIGENCE_RULES = [
    {
        "id": "auto_reply",
        "title": "Auto-Antwort",
        "description": "Abwesenheit, Out-of-Office, automatische Antworten in Fehlermeldungen.",
        "action": "E-Mail wird gesperrt, keine weiteren Sequenz-Mails.",
    },
    {
        "id": "bounce",
        "title": "Bounce / Zustellfehler",
        "description": "Mailbox voll, unbekannter Nutzer, abgelehnte Zustellung.",
        "action": "Sofort auf Blacklist, Enrollment als „bounced“.",
    },
    {
        "id": "do_not_contact",
        "title": "Lead: Kein Kontakt",
        "description": "Status in der Datenbank ist „do_not_contact“.",
        "action": "Empfohlene Blacklist für alle Kampagnen.",
    },
    {
        "id": "manual",
        "title": "Manuell",
        "description": "Von dir oder dem Team gesetzt.",
        "action": "Bleibt dauerhaft gesperrt, bis du es aufhebst.",
    },
]


async def find_recommendations(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    campaign_id: int,
    *,
    limit: int = 100,
) -> List[dict]:
    """Kandidaten für Blacklist, die noch nicht in email_suppressions sind."""
    suppressed = await _suppressed_emails(db, tenant_id)
    seen_emails: set[str] = set()
    recs: List[dict] = []

    failed = await db.execute(
        select(EmailOutbox, Lead)
        .join(Lead, Lead.id == EmailOutbox.lead_id)
        .where(
            EmailOutbox.campaign_id == campaign_id,
            EmailOutbox.tenant_id == tenant_id,
            EmailOutbox.status == OutboxStatus.FAILED,
            EmailOutbox.error_message.isnot(None),
        )
        .limit(300)
    )
    for outbox, lead in failed.all():
        kind = _classify_error(outbox.error_message)
        if not kind:
            continue
        email = (outbox.to_email or "").strip().lower()
        if not email or email in suppressed or email in seen_emails:
            continue
        seen_emails.add(email)
        recs.append(
            {
                "lead_id": lead.id,
                "email": email,
                "company_name": lead.company_name or "—",
                "signal": kind,
                "confidence": "high",
                "note": (outbox.error_message or "")[:280],
                "campaign_id": campaign_id,
            }
        )

    enroll_rows = await db.execute(
        select(EmailCampaignEnrollment, Lead)
        .join(Lead, Lead.id == EmailCampaignEnrollment.lead_id)
        .where(
            EmailCampaignEnrollment.campaign_id == campaign_id,
            EmailCampaignEnrollment.tenant_id == tenant_id,
            Lead.status == LeadStatus.DO_NOT_CONTACT,
        )
        .limit(200)
    )
    for _enr, lead in enroll_rows.all():
        email = _recipient_email(lead)
        if not email or email in suppressed or email in seen_emails:
            continue
        seen_emails.add(email)
        recs.append(
            {
                "lead_id": lead.id,
                "email": email,
                "company_name": lead.company_name or "—",
                "signal": "do_not_contact",
                "confidence": "high",
                "note": "Lead-Status: Kein Kontakt",
                "campaign_id": campaign_id,
            }
        )

    ar_rows = await db.execute(
        select(EmailCampaignEnrollment, Lead)
        .join(Lead, Lead.id == EmailCampaignEnrollment.lead_id)
        .where(
            EmailCampaignEnrollment.campaign_id == campaign_id,
            EmailCampaignEnrollment.tenant_id == tenant_id,
            EmailCampaignEnrollment.auto_reply_at.isnot(None),
        )
        .limit(100)
    )
    for _enr, lead in ar_rows.all():
        email = _recipient_email(lead)
        if not email or email in suppressed or email in seen_emails:
            continue
        seen_emails.add(email)
        recs.append(
            {
                "lead_id": lead.id,
                "email": email,
                "company_name": lead.company_name or "—",
                "signal": "auto_reply",
                "confidence": "medium",
                "note": "Auto-Reply erkannt, noch nicht global gesperrt",
                "campaign_id": campaign_id,
            }
        )

    return recs[:limit]


async def count_analyzing(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    campaign_id: int,
) -> int:
    """Fehlgeschlagene Mails ohne klare Klassifikation — weiter analysieren."""
    failed = await db.execute(
        select(EmailOutbox.error_message).where(
            EmailOutbox.campaign_id == campaign_id,
            EmailOutbox.tenant_id == tenant_id,
            EmailOutbox.status == OutboxStatus.FAILED,
        )
    )
    n = 0
    for (msg,) in failed.all():
        if msg and not _classify_error(msg):
            n += 1
    return n


async def get_outreach_intelligence(
    db: AsyncSession,
    campaign_id: int,
    tenant_id: uuid.UUID,
) -> Optional[dict]:
    from app.services.campaign_performance_service import get_campaign_performance

    perf = await get_campaign_performance(db, campaign_id, tenant_id, run_scan=False)
    if not perf:
        return None

    recommendations = await find_recommendations(db, tenant_id, campaign_id)
    analyzing = await count_analyzing(db, tenant_id, campaign_id)

    return {
        "campaign_id": perf["campaign_id"],
        "campaign_name": perf["campaign_name"],
        "summary": {
            "blacklisted": perf["summary"]["blacklist_count"],
            "auto_replies": perf["summary"]["auto_reply_count"],
            "recommended": len(recommendations),
            "analyzing": analyzing,
        },
        "rules": INTELLIGENCE_RULES,
        "auto_replies": perf["auto_replies"],
        "blacklist": perf["blacklist"],
        "recommendations": recommendations,
    }


async def apply_recommendations(
    db: AsyncSession,
    campaign_id: int,
    tenant_id: uuid.UUID,
    lead_ids: List[int],
) -> dict:
    applied = skipped = 0
    if not lead_ids:
        recs = await find_recommendations(db, tenant_id, campaign_id)
        lead_ids = [r["lead_id"] for r in recs]

    for lead_id in lead_ids:
        ok = await manual_blacklist_lead(db, campaign_id, tenant_id, lead_id)
        if ok:
            applied += 1
        else:
            skipped += 1
    return {"applied": applied, "skipped": skipped}


async def scan_and_refresh(
    db: AsyncSession,
    campaign_id: int,
    tenant_id: uuid.UUID,
) -> dict:
    c = await load_campaign(db, campaign_id, tenant_id)
    if not c:
        return {"error": "not_found"}
    result = await scan_campaign_signals(db, c, tenant_id)
    recs = await find_recommendations(db, tenant_id, campaign_id)
    result["recommendations_found"] = len(recs)
    return result
