from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class CampaignReplyInbound(BaseModel):
    """Webhook / manuell: eingehende Antwort auf eine Kampagne."""

    from_email: str = Field(..., min_length=3, max_length=320)
    subject: Optional[str] = Field(None, max_length=500)
    body_text: Optional[str] = None
    body_html: Optional[str] = None
    lead_id: Optional[int] = None
    campaign_id: Optional[int] = None
    received_at: Optional[datetime] = None


class CampaignReplyResponse(BaseModel):
    id: int
    lead_id: int
    campaign_id: Optional[int] = None
    campaign_name: Optional[str] = None
    enrollment_id: Optional[int] = None
    from_email: str
    subject: Optional[str] = None
    body_text: Optional[str] = None
    body_html: Optional[str] = None
    is_auto_reply: bool
    received_at: datetime

    model_config = {"from_attributes": True}


class CampaignReplyHandleResult(BaseModel):
    ok: bool
    lead_id: int
    reply_id: int
    moved_to_waiting: bool
    is_auto_reply: bool
    message: str


class InboundUnmatchedItem(BaseModel):
    id: int
    from_email: str
    to_emails: list[str] = Field(default_factory=list)
    subject: Optional[str] = None
    body_preview: Optional[str] = None
    body_text: Optional[str] = None
    source_key: str
    received_at: Optional[datetime] = None
    created_at: datetime


class InboundUnmatchedAssign(BaseModel):
    lead_id: int = Field(..., ge=1)
    campaign_id: Optional[int] = None


class InboundUnmatchedAssignResult(BaseModel):
    ok: bool
    lead_id: int
    reply_id: int
    company_name: str
    message: str
