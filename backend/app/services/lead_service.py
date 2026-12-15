"""Lead scoring and filtering service."""

import re
import uuid

from sqlalchemy import and_, cast, func, not_, or_, select, String
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.db_utils import (
    lead_custom_search_query_expr,
    lead_search_query_ilike,
    tags_exclude_enrich_attempted,
    tags_include_enrich_attempted,
)
from app.core.lead_channels import sources_for_channel
from app.models.lead import DataSource, Lead, LeadStatus, SALES_PIPELINE_STATUSES
from app.schemas.lead import LeadFilter


def tenant_leads(tenant_id: uuid.UUID):
    return select(Lead).where(Lead.tenant_id == tenant_id)


def _normalized_email_expr():
    return func.lower(func.coalesce(Lead.email, Lead.contact_email, ""))


def duplicate_keep_condition(tenant_id: uuid.UUID):
    """Behält pro E-Mail den ältesten Lead (min id); ohne E-Mail immer sichtbar."""
    email_norm = _normalized_email_expr()
    keepers = (
        select(func.min(Lead.id))
        .where(Lead.tenant_id == tenant_id)
        .group_by(email_norm)
        .having(email_norm != "")
    )
    return or_(email_norm == "", Lead.id.in_(keepers))


def calculate_lead_score(lead: Lead) -> float:
    score = 0.0

    if lead.email:
        score += 25
    if lead.phone:
        score += 15
    if lead.website:
        score += 10
    if lead.linkedin_url:
        score += 10
    if lead.contact_name:
        score += 10
    if getattr(lead, "contact_email", None):
        score += 12
    if lead.geschaeftsfuehrer:
        score += 8
    if lead.handelsregister_number:
        score += 7
    if lead.ust_id:
        score += 5
    if lead.street and lead.postal_code and lead.city:
        score += 10
    if lead.industry:
        score += 5
    if lead.employee_count:
        if lead.employee_count >= 50:
            score += 10
        elif lead.employee_count >= 10:
            score += 7
        elif lead.employee_count >= 3:
            score += 4

    if lead.status == LeadStatus.QUALIFIED:
        score += 5
    elif lead.status == LeadStatus.DO_NOT_CONTACT:
        score = 0

    return min(score, 100.0)


def build_filter_conditions(filters: LeadFilter, tenant_id: uuid.UUID) -> list:
    """WHERE-Bedingungen für Lead-Liste und COUNT (ohne Sortierung)."""
    conditions = []

    if filters.archive_only:
        conditions.append(Lead.status == LeadStatus.REJECTED)
    elif filters.exclude_archived:
        conditions.append(Lead.status != LeadStatus.REJECTED)

    if filters.exclude_sales_pipeline and not filters.status:
        conditions.append(Lead.status.notin_(tuple(SALES_PIPELINE_STATUSES)))

    if filters.exclude_duplicates:
        conditions.append(duplicate_keep_condition(tenant_id))

    if filters.search:
        term = f"%{filters.search}%"
        conditions.append(
            or_(
                Lead.company_name.ilike(term),
                Lead.email.ilike(term),
                Lead.city.ilike(term),
                Lead.industry.ilike(term),
                Lead.contact_name.ilike(term),
                Lead.geschaeftsfuehrer.ilike(term),
            )
        )

    if filters.branche_terms:
        terms = [t.strip() for t in filters.branche_terms if t and str(t).strip()]
        if terms:
            if settings.is_sqlite:
                branche_clauses = []
                for raw in terms:
                    pat = f"%{raw}%"
                    branche_clauses.extend(
                        [
                            Lead.industry.ilike(pat),
                            Lead.company_name.ilike(pat),
                            lead_search_query_ilike(raw),
                        ]
                    )
                conditions.append(or_(*branche_clauses))
            else:
                pattern = "|".join(re.escape(t) for t in terms)
                sq = lead_custom_search_query_expr()
                conditions.append(
                    or_(
                        Lead.industry.op("~*")(pattern),
                        Lead.company_name.op("~*")(pattern),
                        sq.op("~*")(pattern),
                    )
                )

    if filters.bundesland:
        conditions.append(Lead.bundesland.in_(filters.bundesland))
    if filters.city:
        city_parts = [c.strip() for c in filters.city if c and str(c).strip()]
        if city_parts:
            conditions.append(
                or_(*[Lead.city.ilike(f"%{c}%") for c in city_parts])
            )
    if filters.postal_code_prefix:
        conditions.append(Lead.postal_code.startswith(filters.postal_code_prefix))
    if filters.industry:
        conditions.append(Lead.industry.in_(filters.industry))
    if filters.exclude_industry:
        excluded = [x for x in filters.exclude_industry if x is not None and str(x).strip()]
        if excluded:
            conditions.append(
                or_(Lead.industry.is_(None), Lead.industry.notin_(excluded))
            )
    if filters.nace_code:
        conditions.append(Lead.nace_code.in_(filters.nace_code))
    if filters.lead_channel:
        ch_sources = sources_for_channel(filters.lead_channel)
        if ch_sources:
            conditions.append(Lead.source.in_(ch_sources))
    if filters.source:
        srcs = [
            s if isinstance(s, DataSource) else DataSource(s.value if hasattr(s, "value") else s)
            for s in filters.source
        ]
        conditions.append(Lead.source.in_(srcs))
    if filters.status and not filters.archive_only:
        conditions.append(Lead.status.in_([LeadStatus(s.value) for s in filters.status]))
    if filters.legal_form:
        conditions.append(Lead.legal_form.in_(filters.legal_form))
    if filters.employee_range:
        conditions.append(Lead.employee_range.in_(filters.employee_range))

    if filters.has_email is True:
        conditions.append(
            or_(Lead.email.isnot(None), Lead.contact_email.isnot(None))
        )
    elif filters.has_email is False:
        conditions.append(
            and_(Lead.email.is_(None), Lead.contact_email.is_(None))
        )

    if filters.has_phone is True:
        conditions.append(Lead.phone.isnot(None))
    elif filters.has_phone is False:
        conditions.append(Lead.phone.is_(None))

    if filters.has_website is True:
        conditions.append(Lead.website.isnot(None))
    elif filters.has_website is False:
        conditions.append(Lead.website.is_(None))

    if filters.has_linkedin is True:
        conditions.append(Lead.linkedin_url.isnot(None))
    elif filters.has_linkedin is False:
        conditions.append(Lead.linkedin_url.is_(None))

    if filters.has_contact_email is True:
        conditions.append(Lead.contact_email.isnot(None))
    elif filters.has_contact_email is False:
        conditions.append(Lead.contact_email.is_(None))

    if filters.min_score is not None:
        conditions.append(Lead.lead_score >= filters.min_score)
    if filters.max_score is not None:
        conditions.append(Lead.lead_score <= filters.max_score)
    if filters.min_employees is not None:
        conditions.append(Lead.employee_count >= filters.min_employees)
    if filters.max_employees is not None:
        conditions.append(Lead.employee_count <= filters.max_employees)
    if filters.created_after:
        conditions.append(Lead.created_at >= filters.created_after)
    if filters.created_before:
        conditions.append(Lead.created_at <= filters.created_before)

    if filters.tags:
        for tag in filters.tags:
            conditions.append(Lead.tags.contains([tag]))

    if filters.lead_ids:
        conditions.append(Lead.id.in_(filters.lead_ids))

    return conditions


def apply_filters(query, filters: LeadFilter, tenant_id: uuid.UUID):
    conditions = build_filter_conditions(filters, tenant_id)
    if conditions:
        query = query.where(and_(*conditions))

    sort_column = getattr(Lead, filters.sort_by, Lead.lead_score)
    if filters.sort_order == "asc":
        query = query.order_by(sort_column.asc())
    else:
        query = query.order_by(sort_column.desc())

    return query


async def get_filtered_leads(
    db: AsyncSession, filters: LeadFilter, tenant_id: uuid.UUID
) -> tuple[list[Lead], int]:
    conditions = build_filter_conditions(filters, tenant_id)
    count_stmt = select(func.count(Lead.id)).where(Lead.tenant_id == tenant_id)
    if conditions:
        count_stmt = count_stmt.where(and_(*conditions))
    total = (await db.execute(count_stmt)).scalar() or 0

    filtered = apply_filters(tenant_leads(tenant_id), filters, tenant_id)
    offset = (filters.page - 1) * filters.page_size
    result = await db.execute(filtered.offset(offset).limit(filters.page_size))
    return list(result.scalars().all()), int(total)


async def stream_filtered_leads(
    db: AsyncSession,
    filters: LeadFilter,
    tenant_id: uuid.UUID,
    batch_size: int = 500,
):
    """Yield leads in batches — für CSV-Export ohne RAM-Spitze."""
    base_query = tenant_leads(tenant_id)
    filtered = apply_filters(base_query, filters, tenant_id)
    offset = 0
    while True:
        batch_q = filtered.offset(offset).limit(batch_size)
        result = await db.execute(batch_q)
        batch = list(result.scalars().all())
        if not batch:
            break
        for lead in batch:
            yield lead
        if len(batch) < batch_size:
            break
        offset += batch_size


async def get_stats_summary(db: AsyncSession, tenant_id: uuid.UUID) -> dict:
    """Schnelle KPIs für Dashboard-Karten (eine DB-Runde)."""
    scoped = and_(
        Lead.tenant_id == tenant_id,
        Lead.status != LeadStatus.REJECTED,
        duplicate_keep_condition(tenant_id),
    )
    has_email_expr = or_(Lead.email.isnot(None), Lead.contact_email.isnot(None))
    row = (
        await db.execute(
            select(
                func.count(Lead.id),
                func.count(Lead.id).filter(has_email_expr),
                func.count(Lead.id).filter(Lead.status == LeadStatus.QUALIFIED),
                func.avg(Lead.lead_score),
            ).where(scoped)
        )
    ).one()
    total = int(row[0] or 0)
    with_email = int(row[1] or 0)
    qualified = int(row[2] or 0)
    avg_score = round(float(row[3] or 0.0), 1)
    archived = (
        await db.execute(
            select(func.count(Lead.id)).where(
                Lead.tenant_id == tenant_id,
                Lead.status == LeadStatus.REJECTED,
            )
        )
    ).scalar() or 0
    return {
        "total_leads": total,
        "archived_leads": int(archived),
        "with_email": with_email,
        "without_email": total - with_email,
        "with_website_no_email": 0,
        "enrich_pending": 0,
        "enrich_attempted_no_email": 0,
        "with_phone": 0,
        "qualified": qualified,
        "avg_score": avg_score,
        "by_bundesland": {},
        "by_industry": {},
        "by_source": {},
    }


async def get_stats(db: AsyncSession, tenant_id: uuid.UUID) -> dict:
    scoped = and_(Lead.tenant_id == tenant_id, Lead.status != LeadStatus.REJECTED)
    archived = (
        await db.execute(
            select(func.count(Lead.id)).where(
                Lead.tenant_id == tenant_id,
                Lead.status == LeadStatus.REJECTED,
            )
        )
    ).scalar() or 0
    total = (await db.execute(select(func.count(Lead.id)).where(scoped))).scalar() or 0
    with_email = (
        await db.execute(select(func.count(Lead.id)).where(scoped, Lead.email.isnot(None)))
    ).scalar() or 0
    with_phone = (
        await db.execute(select(func.count(Lead.id)).where(scoped, Lead.phone.isnot(None)))
    ).scalar() or 0
    qualified = (
        await db.execute(
            select(func.count(Lead.id)).where(scoped, Lead.status == LeadStatus.QUALIFIED)
        )
    ).scalar() or 0
    avg_score = (
        await db.execute(select(func.avg(Lead.lead_score)).where(scoped))
    ).scalar() or 0.0

    bl_result = await db.execute(
        select(Lead.bundesland, func.count(Lead.id))
        .where(scoped, Lead.bundesland.isnot(None))
        .group_by(Lead.bundesland)
        .order_by(func.count(Lead.id).desc())
        .limit(15)
    )
    by_bundesland = {row[0]: row[1] for row in bl_result.all()}

    ind_result = await db.execute(
        select(Lead.industry, func.count(Lead.id))
        .where(scoped, Lead.industry.isnot(None))
        .group_by(Lead.industry)
        .order_by(func.count(Lead.id).desc())
        .limit(15)
    )
    by_industry = {row[0]: row[1] for row in ind_result.all()}

    src_result = await db.execute(
        select(Lead.source, func.count(Lead.id)).where(scoped).group_by(Lead.source)
    )
    by_source = {row[0].value: row[1] for row in src_result.all()}

    without_email = total - with_email
    with_website_no_email = (
        await db.execute(
            select(func.count(Lead.id)).where(
                scoped,
                Lead.email.is_(None),
                Lead.website.isnot(None),
            )
        )
    ).scalar() or 0
    enrich_pending = (
        await db.execute(
            select(func.count(Lead.id)).where(
                scoped,
                Lead.email.is_(None),
                Lead.website.isnot(None),
                tags_exclude_enrich_attempted(),
            )
        )
    ).scalar() or 0
    enrich_attempted_no_email = (
        await db.execute(
            select(func.count(Lead.id)).where(
                scoped,
                Lead.email.is_(None),
                Lead.website.isnot(None),
                tags_include_enrich_attempted(),
            )
        )
    ).scalar() or 0

    return {
        "total_leads": total,
        "archived_leads": archived,
        "with_email": with_email,
        "without_email": without_email,
        "with_website_no_email": with_website_no_email,
        "enrich_pending": enrich_pending,
        "enrich_attempted_no_email": enrich_attempted_no_email,
        "with_phone": with_phone,
        "qualified": qualified,
        "avg_score": round(float(avg_score), 1),
        "by_bundesland": by_bundesland,
        "by_industry": by_industry,
        "by_source": by_source,
    }
