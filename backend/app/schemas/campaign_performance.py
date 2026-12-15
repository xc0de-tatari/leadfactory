"""Performance-Dashboard für Outreach-Kampagnen."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class OutboxRowResponse(BaseModel):
    id: int
    lead_id: int
    company_name: str
    to_email: str
    subject: str
    step_order: int
    status: str
    scheduled_at: datetime
    sent_at: Optional[datetime] = None
    error_message: Optional[str] = None


class EnrollmentSignalResponse(BaseModel):
    enrollment_id: int
    lead_id: int
    company_name: str
    email: str
    open_score: float
    status: str
    auto_reply_at: Optional[datetime] = None
    blacklisted_at: Optional[datetime] = None
    reason: Optional[str] = None
    note: Optional[str] = None


class SuppressionRowResponse(BaseModel):
    id: int
    email: str
    lead_id: Optional[int] = None
    company_name: Optional[str] = None
    reason: str
    note: Optional[str] = None
    detected_at: datetime


class PerformanceSummary(BaseModel):
    enrolled: int
    sent: int
    pending: int
    failed: int
    sending: int
    cancelled: int
    avg_open_score: float
    auto_reply_count: int
    blacklist_count: int
    completed: int
    active_enrollments: int


class ScanSignalsResult(BaseModel):
    auto_reply_detected: int
    bounce_detected: int
    do_not_contact: int
    scores_updated: int
    recommendations_found: int = 0


class CampaignPerformanceResponse(BaseModel):
    campaign_id: int
    campaign_name: str
    status: str
    summary: PerformanceSummary
    sent: List[OutboxRowResponse]
    planned: List[OutboxRowResponse]
    auto_replies: List[EnrollmentSignalResponse]
    blacklist: List[SuppressionRowResponse]
    enrollments_sample: List[EnrollmentSignalResponse]


class BlacklistRequest(BaseModel):
    lead_id: int
    note: Optional[str] = None
