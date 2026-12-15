"""Sales Hub: Kommentare, Benachrichtigungen, Outreach pro Lead."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class SalesUserProfile(BaseModel):
    user_id: str
    display_name: str
    avatar_url: Optional[str] = None
    role: Optional[str] = None


class TeamMemberResponse(BaseModel):
    user_id: str
    display_name: str
    avatar_url: Optional[str] = None
    role: str


class LeadCommentCreate(BaseModel):
    body: str = Field(..., min_length=1, max_length=8000)
    mention_user_ids: List[str] = Field(default_factory=list)
    author_name: Optional[str] = None
    author_avatar_url: Optional[str] = None


class LeadCommentResponse(BaseModel):
    id: int
    lead_id: int
    author_user_id: Optional[str] = None
    author_name: str
    author_avatar_url: Optional[str] = None
    body: str
    mentions: List[str] = Field(default_factory=list)
    created_at: datetime


class AiPolishRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=4000)
    context: Optional[str] = None


class AiPolishResponse(BaseModel):
    text: str


class SalesNotificationResponse(BaseModel):
    id: int
    kind: str
    title: str
    body: Optional[str] = None
    lead_id: Optional[int] = None
    lead_company_name: Optional[str] = None
    payload: dict = Field(default_factory=dict)
    read: bool
    resolved: bool = False
    created_at: datetime


class NotificationResolveRequest(BaseModel):
    feedback: str = Field(..., min_length=1, max_length=64)
    comment: Optional[str] = Field(None, max_length=4000)
    author_name: Optional[str] = None


class ResolveItemRequest(BaseModel):
    lead_id: int
    item_type: str = Field(..., pattern="^(task|appointment|call)$")
    item_id: int
    feedback: str = Field(..., min_length=1, max_length=64)
    comment: Optional[str] = Field(None, max_length=4000)
    author_name: Optional[str] = None


class DismissItemRequest(BaseModel):
    lead_id: int
    item_type: str = Field(..., pattern="^(task|appointment|call)$")
    item_id: int


class LeadOutreachRound(BaseModel):
    step_order: int
    label: str
    status: str
    subject: Optional[str] = None
    sent_at: Optional[datetime] = None
    scheduled_at: Optional[datetime] = None


class LeadOutreachCampaign(BaseModel):
    campaign_id: int
    campaign_name: str
    enrollment_id: int
    enrollment_status: str
    open_score: float
    current_step_order: int
    rounds: List[LeadOutreachRound] = Field(default_factory=list)


class LeadOutreachSummary(BaseModel):
    lead_id: int
    campaigns: List[LeadOutreachCampaign] = Field(default_factory=list)
