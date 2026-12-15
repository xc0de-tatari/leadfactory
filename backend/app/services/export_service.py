"""Streaming CSV export für große Lead-Listen."""

from __future__ import annotations

import csv
import io
import re
from typing import AsyncIterator, Optional

from sqlalchemy.ext.asyncio import AsyncSession

import uuid

from sqlalchemy import func, select

from app.models.lead import Lead
from app.models.lead_group import LeadGroupMember
from app.schemas.lead import LeadFilter
from app.services.lead_group_service import get_group
from app.services.lead_service import apply_filters, tenant_leads

MAX_EXPORT_ROWS = 60_000
SELECTED_ID_BATCH = 500

CSV_HEADER = [
    "Firma", "E-Mail", "Personen-E-Mail", "Telefon", "Website",
    "Ansprechpartner", "Rolle", "GF",
    "Straße", "PLZ", "Stadt", "Bundesland", "Land", "Branche",
    "Score", "Status", "Quelle", "Kanal",
]


def lead_to_row(lead) -> list:
    from app.core.lead_channels import channel_for_source

    channel = channel_for_source(lead.source).value
    values = [
        lead.company_name,
        lead.email or "",
        getattr(lead, "contact_email", None) or "",
        lead.phone or "",
        lead.website or "",
        lead.contact_name or "",
        lead.contact_role or "",
        lead.geschaeftsfuehrer or "",
        lead.street or "",
        lead.postal_code or "",
        lead.city or "",
        lead.bundesland or "",
        lead.country or "",
        lead.industry or "",
        lead.lead_score,
        lead.status.value,
        lead.source.value,
        channel,
    ]
    return [safe_export_cell(value) for value in values]


def safe_export_cell(value):
    if not isinstance(value, str):
        return value
    # Excel disallows control characters; imported text must never become formulas.
    value = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", value)
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")):
        return "'" + value
    return value


def selected_export_ids(filters):
    if filters.lead_ids is None:
        return None
    ids = list(dict.fromkeys(filters.lead_ids))
    if not ids:
        raise ValueError("Bitte mindestens einen Lead auswählen.")
    if len(ids) > MAX_EXPORT_ROWS:
        raise ValueError("Maximal 60.000 Leads pro Export. Bitte Auswahl eingrenzen.")
    return ids


async def validate_export(db, filters, tenant_id):
    """Validate before response headers: selected IDs are authoritative, tenant remains mandatory."""
    ids = selected_export_ids(filters)
    if ids is not None:
        count = 0
        for start in range(0, len(ids), SELECTED_ID_BATCH):
            count += await db.scalar(select(func.count(Lead.id)).where(
                Lead.tenant_id == tenant_id, Lead.id.in_(ids[start:start + SELECTED_ID_BATCH])))
        if count != len(ids):
            raise ValueError("Einige ausgewählte Leads sind nicht mehr verfügbar. Bitte Auswahl neu laden.")
        return count
    query = apply_filters(tenant_leads(tenant_id), filters, tenant_id)
    count = await db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    if count > MAX_EXPORT_ROWS:
        raise ValueError("Mehr als 60.000 Treffer. Bitte den Export mit Filtern eingrenzen.")
    return count


async def stream_export_leads(db, filters, tenant_id, batch_size=500):
    ids = selected_export_ids(filters)
    if ids is not None:
        for start in range(0, len(ids), SELECTED_ID_BATCH):
            chunk = ids[start:start + SELECTED_ID_BATCH]
            rows = (await db.execute(tenant_leads(tenant_id).where(Lead.id.in_(chunk)))).scalars().all()
            by_id = {row.id: row for row in rows}
            for lead_id in chunk:
                if lead_id in by_id:
                    yield by_id[lead_id]
        return
    query = apply_filters(tenant_leads(tenant_id), filters, tenant_id).order_by(Lead.id.asc())
    offset = 0
    while True:
        rows = (await db.execute(query.offset(offset).limit(batch_size))).scalars().all()
        for row in rows:
            yield row
        if len(rows) < batch_size:
            return
        offset += batch_size



def _sort_column(sort_by: str):
    col = getattr(Lead, sort_by, None)
    return col if col is not None else Lead.lead_score


async def resolve_export_leads(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    *,
    filters: Optional[LeadFilter] = None,
    group_id: Optional[int] = None,
    max_leads: int = 500,
) -> dict:
    """IDs für Export/Gruppe — nach aktuellem Filter oder Ordner."""
    if not 1 <= int(max_leads) <= MAX_EXPORT_ROWS:
        raise ValueError("Auswahl muss zwischen 1 und 60.000 Leads liegen.")
    cap = int(max_leads)

    if group_id is not None:
        group = await get_group(db, group_id, tenant_id)
        if not group:
            raise ValueError("Gruppe nicht gefunden")
        q = (
            select(Lead.id)
            .join(LeadGroupMember, LeadGroupMember.lead_id == Lead.id)
            .where(
                LeadGroupMember.group_id == group_id,
                Lead.tenant_id == tenant_id,
            )
            .order_by(Lead.lead_score.desc(), Lead.id.asc())
        )
        total = await db.scalar(select(func.count()).select_from(q.order_by(None).subquery()))
        ids = list((await db.execute(q.limit(cap))).scalars())
        return {"lead_ids": ids, "total_matched": total, "export_count": len(ids)}

    if not filters:
        filters = LeadFilter()

    base = tenant_leads(tenant_id)
    filtered = apply_filters(base, filters, tenant_id)
    total = (await db.execute(select(func.count()).select_from(filtered.subquery()))).scalar() or 0

    col = _sort_column(filters.sort_by)
    ordered = filtered.order_by(
        col.asc() if filters.sort_order == "asc" else col.desc()
    )
    result = await db.execute(ordered.order_by(Lead.id.asc()).limit(cap))
    ids = [lead.id for lead in result.scalars().all()]
    return {
        "lead_ids": ids,
        "total_matched": int(total),
        "export_count": len(ids),
    }


async def stream_csv(
    db: AsyncSession,
    filters: LeadFilter,
    tenant_id,
    batch_size: int = 500,
    *,
    max_rows: Optional[int] = None,
) -> AsyncIterator[str]:
    """Yield CSV chunks (header + rows) for StreamingResponse."""
    await validate_export(db, filters, tenant_id)
    yield "\ufeff"
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(CSV_HEADER)
    yield buf.getvalue()
    buf.seek(0)
    buf.truncate(0)

    count = 0
    async for lead in stream_export_leads(db, filters, tenant_id, batch_size=batch_size):
        writer.writerow(lead_to_row(lead))
        chunk = buf.getvalue()
        if chunk:
            yield chunk
        buf.seek(0)
        buf.truncate(0)
        count += 1
        # max_rows is retained for call compatibility; never silently truncate selection.


async def build_xlsx(
    db: AsyncSession,
    filters: LeadFilter,
    tenant_id,
    *,
    max_rows: Optional[int] = None,
) -> bytes:
    """Excel-Export für explizit ausgewählte Lead-IDs."""
    from openpyxl import Workbook

    await validate_export(db, filters, tenant_id)
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("Leads")
    sheet.append(CSV_HEADER)
    async for lead in stream_export_leads(db, filters, tenant_id, batch_size=500):
        sheet.append(lead_to_row(lead))
    buf = io.BytesIO()
    workbook.save(buf)
    return buf.getvalue()
