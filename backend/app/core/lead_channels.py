"""Lead-Kanäle: Google Business vs. Direct (ohne extra DB-Spalte)."""

from __future__ import annotations

from enum import Enum
from typing import List, Optional

from app.models.lead import DataSource


class LeadChannel(str, Enum):
    GOOGLE_BUSINESS = "google_business"
    DIRECT = "direct"


GOOGLE_BUSINESS_SOURCES = frozenset({DataSource.GOOGLE_PLACES})
DIRECT_SOURCES = frozenset({
    DataSource.IMPRESSUM,
    DataSource.CSV_IMPORT,
    DataSource.MANUAL,
    DataSource.LINKEDIN_EXPORT,
})


def channel_for_source(source: DataSource) -> LeadChannel:
    if source in GOOGLE_BUSINESS_SOURCES:
        return LeadChannel.GOOGLE_BUSINESS
    return LeadChannel.DIRECT


def sources_for_channel(channel: str) -> Optional[List[DataSource]]:
    try:
        ch = LeadChannel(channel)
    except ValueError:
        return None
    if ch == LeadChannel.GOOGLE_BUSINESS:
        return list(GOOGLE_BUSINESS_SOURCES)
    return list(DIRECT_SOURCES)
