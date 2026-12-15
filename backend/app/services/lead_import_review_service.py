"""Nach dem Import: Batch analysieren, Aufräum-Tasks, Gruppen-Zuordnung abschließen."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime
from typing import Dict, List, Literal, Optional, Tuple

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.lead import Lead, LeadStatus
from app.services.lead_archive_service import apply_status_archive_rules
from app.services.lead_dedup_service import normalize_email, purge_duplicate_leads_in_ids
from app.services.lead_group_service import add_members, create_group, get_group

ReviewAction = Literal[
    "remove_duplicates_batch",
    "archive_without_email",
    "delete_without_email",
]


def _has_reachable_email(lead: Lead) -> bool:
    return bool(normalize_email(lead.email) or normalize_email(lead.contact_email))


async def _load_batch_leads(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    lead_ids: List[int],
) -> List[Lead]:
    if not lead_ids:
        return []
    result = await db.execute(
        select(Lead).where(Lead.tenant_id == tenant_id, Lead.id.in_(lead_ids))
    )
    return list(result.scalars().all())


def _duplicate_groups(leads: List[Lead]) -> List[List[int]]:
    by_email: Dict[str, List[int]] = defaultdict(list)
    for lead in leads:
        key = normalize_email(lead.email) or normalize_email(lead.contact_email)
        if not key:
            continue
        by_email[key].append(int(lead.id))
    return [sorted(ids) for ids in by_email.values() if len(ids) > 1]


def _build_tasks(
    *,
    without_email_count: int,
    duplicate_count: int,
) -> List[dict]:
    tasks: List[dict] = []
    if duplicate_count > 0:
        tasks.append(
            {
                "id": "remove_duplicates_batch",
                "title": "Duplikate im Import bereinigen",
                "description": (
                    f"{duplicate_count} Lead(s) teilen sich dieselbe E-Mail in diesem Upload. "
                    "Ich behalte jeweils den ältesten Datensatz und entferne die jüngeren Kopien."
                ),
                "count": duplicate_count,
                "severity": "warning",
            }
        )
    if without_email_count > 0:
        tasks.append(
            {
                "id": "archive_without_email",
                "title": "Leads ohne E-Mail archivieren",
                "description": (
                    f"{without_email_count} importierte Lead(s) haben keine E-Mail — "
                    "für Outreach unbrauchbar. Status „Abgelehnt“ und ins Archiv."
                ),
                "count": without_email_count,
                "severity": "warning",
            }
        )
        tasks.append(
            {
                "id": "delete_without_email",
                "title": "Leads ohne E-Mail löschen",
                "description": (
                    f"{without_email_count} Lead(s) ohne E-Mail dauerhaft aus der Datenbank entfernen."
                ),
                "count": without_email_count,
                "severity": "info",
            }
        )
    return tasks


async def analyze_import_batch(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    lead_ids: List[int],
) -> dict:
    leads = await _load_batch_leads(db, tenant_id, lead_ids)
    active_ids = [int(l.id) for l in leads]
    without_email = [int(l.id) for l in leads if not _has_reachable_email(l)]
    dup_groups = _duplicate_groups(leads)
    dup_count = sum(len(g) - 1 for g in dup_groups)

    return {
        "lead_count": len(active_ids),
        "active_lead_ids": active_ids,
        "without_email_ids": without_email,
        "duplicate_groups": dup_groups,
        "duplicate_count": dup_count,
        "tasks": _build_tasks(
            without_email_count=len(without_email),
            duplicate_count=dup_count,
        ),
    }


async def apply_review_action(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    lead_ids: List[int],
    action: ReviewAction,
) -> dict:
    leads = await _load_batch_leads(db, tenant_id, lead_ids)
    if not leads:
        await db.commit()
        return {"affected": 0, "remaining_lead_ids": []}

    batch_ids = {int(l.id) for l in leads}

    if action == "remove_duplicates_batch":
        result = await purge_duplicate_leads_in_ids(db, tenant_id, list(batch_ids))
        remaining = await _load_batch_leads(db, tenant_id, lead_ids)
        return {
            "affected": result["removed"],
            "remaining_lead_ids": [int(l.id) for l in remaining],
            **result,
        }

    if action == "archive_without_email":
        affected = 0
        for lead in leads:
            if _has_reachable_email(lead):
                continue
            old = lead.status.value if lead.status else None
            lead.status = LeadStatus.REJECTED
            apply_status_archive_rules(lead, old)
            affected += 1
        await db.commit()
        remaining = await _load_batch_leads(db, tenant_id, lead_ids)
        return {
            "affected": affected,
            "remaining_lead_ids": [int(l.id) for l in remaining],
        }

    if action == "delete_without_email":
        to_delete = [int(l.id) for l in leads if not _has_reachable_email(l)]
        if to_delete:
            await db.execute(
                delete(Lead).where(
                    Lead.tenant_id == tenant_id,
                    Lead.id.in_(to_delete),
                )
            )
        await db.commit()
        remaining = await _load_batch_leads(db, tenant_id, lead_ids)
        return {
            "affected": len(to_delete),
            "remaining_lead_ids": [int(l.id) for l in remaining],
        }

    raise ValueError(f"Unbekannte Aktion: {action}")


async def finalize_import_group(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    *,
    lead_ids: List[int],
    destination: str,
    group_id: Optional[int],
    group_name: Optional[str],
) -> Tuple[Optional[int], Optional[str], int]:
    leads = await _load_batch_leads(db, tenant_id, lead_ids)
    ids = [int(l.id) for l in leads]
    if not ids:
        await db.commit()
        return None, None, 0

    if destination == "all":
        await db.commit()
        return None, None, len(ids)

    if destination == "new_group":
        name = (group_name or "").strip()
        if not name:
            raise ValueError("Bitte einen Namen für die neue Gruppe angeben.")
        group = await create_group(db, tenant_id, name=name, lead_ids=ids)
        return group.id, group.name, len(ids)

    if destination == "existing_group":
        if not group_id:
            raise ValueError("Bitte eine Gruppe auswählen.")
        grp = await get_group(db, group_id, tenant_id)
        if not grp:
            raise ValueError("Gruppe nicht gefunden.")
        await add_members(db, tenant_id, group_id, ids)
        return group_id, grp.name, len(ids)

    raise ValueError(f"Unbekanntes Ziel: {destination}")
