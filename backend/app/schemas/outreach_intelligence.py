"""Outreach Intelligence: Blacklist, Auto-Reply, Empfehlungen."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel

from app.schemas.campaign_performance import (
    EnrollmentSignalResponse,
    SuppressionRowResponse,
)


class IntelligenceRule(BaseModel):
    id: str
    title: str
    description: str
    action: str


class IntelligenceSummary(BaseModel):
    blacklisted: int
    auto_replies: int
    recommended: int
    analyzing: int


class RecommendationRow(BaseModel):
    lead_id: int
    email: str
    company_name: str
    signal: str
    confidence: str
    note: Optional[str] = None
    campaign_id: Optional[int] = None


class OutreachIntelligenceResponse(BaseModel):
    campaign_id: int
    campaign_name: str
    summary: IntelligenceSummary
    rules: List[IntelligenceRule]
    auto_replies: List[EnrollmentSignalResponse]
    blacklist: List[SuppressionRowResponse]
    recommendations: List[RecommendationRow]


class ApplyRecommendationsRequest(BaseModel):
    lead_ids: List[int] = []


class ApplyRecommendationsResult(BaseModel):
    applied: int
    skipped: int
