"""Lead-Gruppen: Mitgliedschaft, KPIs, Filter-Sync."""

from __future__ import annotations

import uuid
from typing import Dict, List, Optional, Tuple

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError
from sqlalchemy.orm import selectinload

from app.models.lead import Lead, LeadStatus, SALES_PIPELINE_STATUSES
from app.models.lead_group import LeadGroup, LeadGroupMember
from app.schemas.lead import LeadFilter
from app.services.lead_service import get_filtered_leads


async def _stats_for_group(db: AsyncSession, group_id: int) -> Dict[str, int]:
    batch = await _stats_for_groups_batch(db, [group_id])
    return batch.get(
        group_id,
        {"total": 0, "qualified": 0, "not_qualified": 0},
    )


async def _stats_for_groups_batch(
    db: AsyncSession, group_ids: List[int]
) -> Dict[int, Dict[str, int]]:
    if not group_ids:
        return {}
    rows = await db.execute(
        select(
            LeadGroupMember.group_id,
            func.count(LeadGroupMember.lead_id),
            func.count(LeadGroupMember.lead_id).filter(Lead.status == LeadStatus.QUALIFIED),
        )
        .join(Lead, Lead.id == LeadGroupMember.lead_id)
        .where(LeadGroupMember.group_id.in_(group_ids))
        .group_by(LeadGroupMember.group_id)
    )
    out: Dict[int, Dict[str, int]] = {}
    for gid, total, qualified in rows.all():
        total_i = int(total or 0)
        qual_i = int(qualified or 0)
        out[int(gid)] = {
            "total": total_i,
            "qualified": qual_i,
            "not_qualified": total_i - qual_i,
        }
    for gid in group_ids:
        out.setdefault(
            gid,
            {"total": 0, "qualified": 0, "not_qualified": 0},
        )
    return out


async def list_groups(db: AsyncSession, tenant_id: uuid.UUID) -> List[Tuple[LeadGroup, Dict]]:
    result = await db.execute(
        select(LeadGroup)
        .where(LeadGroup.tenant_id == tenant_id)
        .order_by(LeadGroup.updated_at.desc())
    )
    groups = list(result.scalars().all())
    stats_map = await _stats_for_groups_batch(db, [g.id for g in groups])
    return [(g, stats_map[g.id]) for g in groups]


async def get_group(
    db: AsyncSession, group_id: int, tenant_id: uuid.UUID
) -> Optional[LeadGroup]:
    result = await db.execute(
        select(LeadGroup)
        .where(LeadGroup.id == group_id, LeadGroup.tenant_id == tenant_id)
        .options(selectinload(LeadGroup.members))
    )
    return result.scalar_one_or_none()


async def ensure_group_name_available(db, tenant_id, name, *, exclude_group_id=None):
    name = name.strip()
    if not 1 <= len(name) <= 120:
        raise ValueError("Der Ordnername muss zwischen 1 und 120 Zeichen lang sein.")
    query = select(LeadGroup.id).where(LeadGroup.tenant_id == tenant_id, LeadGroup.name == name)
    if exclude_group_id is not None:
        query = query.where(LeadGroup.id != exclude_group_id)
    if (await db.execute(query.limit(1))).scalar_one_or_none() is not None:
        raise ConflictError("Ein Ordner mit diesem Namen existiert bereits. Bitte einen anderen Namen wählen.",
                            code="lead_group_name_conflict")
    return name


async def handle_group_integrity_error(db, exc):
    """Translate only the known name collision; rollback also makes retries safe."""
    await db.rollback()
    detail = str(exc.orig)
    if "uq_lead_group_tenant_name" in detail or "UNIQUE constraint failed: lead_groups.tenant_id, lead_groups.name" in detail:
        raise ConflictError("Ein Ordner mit diesem Namen existiert bereits. Bitte einen anderen Namen wählen.",
                            code="lead_group_name_conflict") from exc
    raise exc


async def create_group(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    *,
    name: str,
    saved_filter: Optional[Dict] = None,
    lead_ids: Optional[List[int]] = None,
) -> LeadGroup:
    name = await ensure_group_name_available(db, tenant_id, name)
    group = LeadGroup(tenant_id=tenant_id, name=name, saved_filter=saved_filter or {})
    db.add(group)
    try:
        await db.flush()
        if lead_ids:
            await add_members(db, tenant_id, group.id, lead_ids)
        await db.commit()
    except IntegrityError as exc:
        await handle_group_integrity_error(db, exc)
    await db.refresh(group)
    return group


async def add_members(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    group_id: int,
    lead_ids: List[int],
) -> int:
    if not lead_ids:
        return 0
    existing = await db.execute(
        select(LeadGroupMember.lead_id).where(
            LeadGroupMember.group_id == group_id,
            LeadGroupMember.lead_id.in_(lead_ids),
        )
    )
    have = set(existing.scalars().all())

    valid = await db.execute(
        select(Lead.id).where(Lead.tenant_id == tenant_id, Lead.id.in_(lead_ids))
    )
    valid_ids = set(valid.scalars().all())

    added = 0
    for lid in lead_ids:
        if lid not in valid_ids or lid in have:
            continue
        db.add(
            LeadGroupMember(
                tenant_id=tenant_id,
                group_id=group_id,
                lead_id=lid,
            )
        )
        added += 1
    await db.commit()
    return added


async def remove_members(
    db: AsyncSession, group_id: int, tenant_id: uuid.UUID, lead_ids: List[int]
) -> int:
    if not lead_ids:
        return 0
    result = await db.execute(
        delete(LeadGroupMember).where(
            LeadGroupMember.group_id == group_id,
            LeadGroupMember.tenant_id == tenant_id,
            LeadGroupMember.lead_id.in_(lead_ids),
        )
    )
    await db.commit()
    return result.rowcount or 0


async def list_group_leads(
    db: AsyncSession,
    group_id: int,
    tenant_id: uuid.UUID,
    *,
    page: int = 1,
    page_size: int = 50,
    sort_by: str = "lead_score",
    sort_order: str = "desc",
) -> tuple[List[Lead], int]:
    """Paginierte Leads einer Gruppe — unabhängig von Sidebar-Filtern."""
    member_leads = (
        select(Lead)
        .join(LeadGroupMember, LeadGroupMember.lead_id == Lead.id)
        .where(
            LeadGroupMember.group_id == group_id,
            LeadGroupMember.tenant_id == tenant_id,
            Lead.tenant_id == tenant_id,
            Lead.status.notin_(tuple(SALES_PIPELINE_STATUSES)),
        )
    )
    count_q = select(func.count()).select_from(member_leads.subquery())
    total = (await db.execute(count_q)).scalar() or 0

    sort_column = getattr(Lead, sort_by, Lead.lead_score)
    ordered = member_leads.order_by(
        sort_column.asc() if sort_order == "asc" else sort_column.desc()
    )
    offset = (page - 1) * page_size
    result = await db.execute(ordered.offset(offset).limit(page_size))
    return list(result.scalars().all()), int(total)


async def member_lead_ids(db: AsyncSession, group_id: int) -> List[int]:
    result = await db.execute(
        select(LeadGroupMember.lead_id)
        .where(LeadGroupMember.group_id == group_id)
        .order_by(LeadGroupMember.added_at.desc())
    )
    return list(result.scalars().all())


async def add_all_from_saved_filter(
    db: AsyncSession, group: LeadGroup, tenant_id: uuid.UUID, *, limit: int = 50_000
) -> int:
    raw = dict(group.saved_filter or {})
    filters = LeadFilter(**{**raw, "page": 1, "page_size": limit})
    leads, _ = await get_filtered_leads(db, filters, tenant_id)
    ids = [l.id for l in leads]
    return await add_members(db, tenant_id, group.id, ids)


async def delete_group(
    db: AsyncSession,
    group_id: int,
    tenant_id: uuid.UUID,
    *,
    delete_leads: bool = False,
) -> Dict[str, int | str]:
    """Ordner löschen — optional alle Mitglieds-Leads mit entfernen."""
    group = await get_group(db, group_id, tenant_id)
    if not group:
        raise ValueError("Gruppe nicht gefunden")

    lead_ids = await member_lead_ids(db, group_id)
    member_count = len(lead_ids)
    leads_deleted = 0

    if delete_leads and lead_ids:
        result = await db.execute(
            delete(Lead).where(
                Lead.tenant_id == tenant_id,
                Lead.id.in_(lead_ids),
            )
        )
        leads_deleted = result.rowcount or 0

    await db.delete(group)
    await db.flush()

    return {
        "group_name": group.name,
        "member_count": member_count,
        "leads_deleted": leads_deleted,
        "leads_released": 0 if delete_leads else member_count,
    }
