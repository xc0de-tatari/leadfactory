"""Datenbank-Helper (SQLite lokal vs. PostgreSQL/Supabase)."""

from __future__ import annotations

from sqlalchemy import String, cast, func, not_, or_

from app.core.config import settings
from app.models.lead import Lead


def lead_custom_search_query_expr():
    """SQL-Ausdruck: custom_fields.search_query als Text (SQLite + Postgres)."""
    if settings.is_sqlite:
        return func.coalesce(func.json_extract(Lead.custom_fields, "$.search_query"), "")
    return func.coalesce(Lead.custom_fields.op("->>")("search_query"), "")


def lead_search_query_ilike(term: str):
    """Filter: custom_fields.search_query enthält term (Google-Places-Suchlabel)."""
    if not term or not term.strip():
        return True
    pat = f"%{term.strip()}%"
    return lead_custom_search_query_expr().ilike(pat)


def lead_search_query_equals(query_label: str):
    """Filter: custom_fields.search_query == query_label (SQLite + Postgres)."""
    if not query_label:
        return True
    return lead_custom_search_query_expr() == query_label


def tags_exclude_enrich_attempted():
    return or_(
        Lead.tags.is_(None),
        not_(cast(Lead.tags, String).like('%"enrich-attempted"%')),
    )


def tags_include_enrich_attempted():
    return cast(Lead.tags, String).like('%"enrich-attempted"%')
