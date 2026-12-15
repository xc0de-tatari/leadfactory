"""Gemeinsame Query-Parameter für Lead-Liste und Export."""

from typing import List, Optional

from fastapi import Query

from app.models.lead import DataSource
from app.schemas.lead import LeadFilter


def split_csv(val: Optional[str]) -> Optional[List[str]]:
    if not val:
        return None
    return [v.strip() for v in val.split(",") if v.strip()]


def lead_filter_from_query(
    search: Optional[str] = None,
    bundesland: Optional[str] = Query(None, description="Komma-getrennt"),
    city: Optional[str] = Query(None, description="Komma-getrennt"),
    postal_code_prefix: Optional[str] = None,
    industry: Optional[str] = Query(None, description="Komma-getrennt"),
    source: Optional[str] = Query(None, description="Komma-getrennt"),
    lead_channel: Optional[str] = Query(None, description="google_business | direct"),
    status: Optional[str] = Query(None, description="Komma-getrennt"),
    tags: Optional[str] = Query(None, description="Komma-getrennt"),
    lead_ids: Optional[str] = Query(None, description="Komma-getrennte Lead-IDs"),
    has_email: Optional[bool] = None,
    has_phone: Optional[bool] = None,
    has_website: Optional[bool] = None,
    has_linkedin: Optional[bool] = None,
    has_contact_email: Optional[bool] = None,
    min_score: Optional[float] = None,
    max_score: Optional[float] = None,
    min_employees: Optional[int] = None,
    max_employees: Optional[int] = None,
    sort_by: str = "lead_score",
    sort_order: str = "desc",
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
) -> LeadFilter:
    raw_sources = split_csv(source)
    parsed_sources = None
    if raw_sources:
        try:
            parsed_sources = [DataSource(s) for s in raw_sources]
        except ValueError:
            parsed_sources = None

    parsed_lead_ids = None
    if lead_ids:
        parsed_lead_ids = []
        for part in lead_ids.split(","):
            part = part.strip()
            if part.isdigit():
                parsed_lead_ids.append(int(part))

    return LeadFilter(
        search=search,
        bundesland=split_csv(bundesland),
        city=split_csv(city),
        lead_ids=parsed_lead_ids or None,
        postal_code_prefix=postal_code_prefix,
        industry=split_csv(industry),
        source=parsed_sources,
        lead_channel=lead_channel,
        status=split_csv(status),
        tags=split_csv(tags),
        has_email=has_email,
        has_phone=has_phone,
        has_website=has_website,
        has_linkedin=has_linkedin,
        has_contact_email=has_contact_email,
        min_score=min_score,
        max_score=max_score,
        min_employees=min_employees,
        max_employees=max_employees,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )
