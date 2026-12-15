"""Verlorene Leads: Archivierung und Wiederherstellung."""

from __future__ import annotations

from datetime import datetime

from app.models.lead import Lead, LeadStatus


def apply_status_archive_rules(lead: Lead, old_status: str | None) -> None:
    """Status rejected → Archiv; Rückkehr aus Archiv → archived_at leeren."""
    new_status = lead.status.value if lead.status else None
    if new_status == LeadStatus.REJECTED.value:
        if old_status != LeadStatus.REJECTED.value:
            lead.archived_at = datetime.utcnow()
    elif old_status == LeadStatus.REJECTED.value and new_status != LeadStatus.REJECTED.value:
        lead.archived_at = None
