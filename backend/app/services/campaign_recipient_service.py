"""Kampagnen-Empfänger: beliebige E-Mail + Anzeigename — ohne vorherigen Lead in der DB."""

from __future__ import annotations

import uuid
from typing import List

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.lead import DataSource, Lead
from app.schemas.email_campaign import EnsureRecipientInput, ResolvedLeadItem
from app.services.lead_dedup_service import find_existing_lead_id, normalize_email
from app.services.lead_service import calculate_lead_score


def _company_from_display(display_name: str, email: str) -> str:
    name = display_name.strip()
    if name:
        return name[:500]
    local = email.split("@", 1)[0].replace(".", " ").replace("_", " ").strip()
    return (local.title() if local else email)[:500]


async def _touch_lead_name(lead: Lead, display_name: str) -> None:
    """Anrede-Felder setzen, wenn noch leer — für korrekte {{anrede}}."""
    name = display_name.strip()
    if not name:
        return
    if not (lead.contact_name or "").strip():
        lead.contact_name = name[:200]
    if not (lead.geschaeftsfuehrer or "").strip():
        lead.geschaeftsfuehrer = name[:300]


async def ensure_campaign_recipients(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    recipients: List[EnsureRecipientInput],
) -> List[ResolvedLeadItem]:
    """Findet Leads per E-Mail oder legt minimalen Datensatz nur für den Versand an."""
    items: List[ResolvedLeadItem] = []
    seen_emails: set[str] = set()

    for raw in recipients:
        email = normalize_email(raw.email)
        if not email or email in seen_emails:
            continue
        seen_emails.add(email)

        display = (raw.display_name or "").strip()
        existing_id = await find_existing_lead_id(
            db, tenant_id, contact_email=email, email=email
        )

        if existing_id and existing_id > 0:
            lead = await db.get(Lead, existing_id)
            if lead and lead.tenant_id == tenant_id:
                await _touch_lead_name(lead, display)
                lead.lead_score = calculate_lead_score(lead)
                items.append(
                    ResolvedLeadItem(
                        id=lead.id,
                        company_name=lead.company_name,
                        email=lead.email,
                        contact_email=lead.contact_email,
                        display_name=display or lead.contact_name or lead.company_name,
                        created=False,
                    )
                )
                continue

        company = _company_from_display(display, email)
        lead = Lead(
            tenant_id=tenant_id,
            company_name=company,
            contact_email=email,
            contact_name=display[:200] if display else None,
            geschaeftsfuehrer=display[:300] if display else None,
            contact_email_source="campaign_audience",
            source=DataSource.MANUAL,
            tags=["kampagne-empfaenger"],
            notes="Manuell als Kampagnen-Empfänger hinzugefügt (Test / Einzelversand).",
        )
        lead.lead_score = calculate_lead_score(lead)
        db.add(lead)
        await db.flush()
        items.append(
            ResolvedLeadItem(
                id=lead.id,
                company_name=lead.company_name,
                email=lead.email,
                contact_email=lead.contact_email,
                display_name=display or company,
                created=True,
            )
        )

    if items:
        await db.commit()

    return items
