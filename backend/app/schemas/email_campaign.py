from datetime import datetime, time, timezone
from typing import Dict, List, Optional

from pydantic import BaseModel, Field, field_serializer, field_validator


class _CampaignDateInput(BaseModel):
    @field_validator("scheduled_start_at", "scheduled_end_at", check_fields=False)
    @classmethod
    def dates_to_database_utc(cls, value):
        if value is None:
            return None
        return value.astimezone(timezone.utc).replace(tzinfo=None) if value.tzinfo else value


class _CampaignDateOutput(BaseModel):
    @field_serializer("scheduled_start_at", "scheduled_end_at", "created_at", "updated_at",
                      "from_date", "to_date", check_fields=False, when_used="json")
    def serialize_utc(self, value):
        if value is None:
            return None
        utc = value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)
        return utc.isoformat()


class CampaignStepCreate(BaseModel):
    step_order: int = 1
    delay_days: int = 0
    subject: str
    body_html: str = ""
    body_text: Optional[str] = None


class CampaignStepResponse(CampaignStepCreate):
    id: int

    model_config = {"from_attributes": True}


class EmailCampaignCreate(_CampaignDateInput):
    name: str
    lead_filter: Dict = Field(default_factory=dict)
    send_window_start: Optional[time] = None
    send_window_end: Optional[time] = None
    timezone: str = "Europe/Berlin"
    max_per_day: int = 100
    sender_ids: List[int] = Field(default_factory=list)
    notes: Optional[str] = None
    scheduled_start_at: Optional[datetime] = None
    scheduled_end_at: Optional[datetime] = None
    auto_activate: bool = True
    planned_via: Optional[str] = None
    steps: List[CampaignStepCreate] = Field(default_factory=list)


class EmailCampaignUpdate(_CampaignDateInput):
    name: Optional[str] = None
    status: Optional[str] = None
    lead_filter: Optional[Dict] = None
    send_window_start: Optional[time] = None
    send_window_end: Optional[time] = None
    timezone: Optional[str] = None
    max_per_day: Optional[int] = None
    sender_ids: Optional[List[int]] = None
    notes: Optional[str] = None
    scheduled_start_at: Optional[datetime] = None
    scheduled_end_at: Optional[datetime] = None
    auto_activate: Optional[bool] = None


class CampaignScheduleRequest(_CampaignDateInput):
    """Kampagne planen — Scheduler startet automatisch zum Startdatum."""

    scheduled_start_at: datetime
    scheduled_end_at: Optional[datetime] = None
    auto_activate: bool = True
    sender_ids: Optional[List[int]] = None
    enroll_now: bool = True
    max_per_day: Optional[int] = None


class CampaignCalendarItem(_CampaignDateOutput):
    id: int
    name: str
    status: str
    scheduled_start_at: Optional[datetime] = None
    scheduled_end_at: Optional[datetime] = None
    timezone: str
    max_per_day: int
    enrolled: int = 0
    pending_sends: int = 0
    sent: int = 0


class CampaignCalendarResponse(_CampaignDateOutput):
    from_date: datetime
    to_date: datetime
    items: List[CampaignCalendarItem]


class SalutationPreviewRequest(BaseModel):
    lead_id: Optional[int] = None
    geschaeftsfuehrer: Optional[str] = None
    contact_name: Optional[str] = None
    company_name: Optional[str] = None


class SalutationPreviewResponse(BaseModel):
    anrede: str
    anrede_komma: str
    geschlecht: str
    vorname: Optional[str] = None
    nachname: Optional[str] = None
    reason: str


class CampaignTestSendRequest(BaseModel):
    lead_id: int
    step_order: int = 1


class CampaignTestSendResponse(BaseModel):
    to_email: str
    subject: str
    dispatch_mode: str


class EmailPreviewRequest(BaseModel):
    lead_id: int
    subject: str
    body_html: str
    body_text: Optional[str] = None
    sender_id: Optional[int] = None


class EmailPreviewResponse(BaseModel):
    subject: str
    body_html: str
    body_text: Optional[str] = None
    merge_context: Dict
    salutation: Dict


class ResolveRecipientsRequest(BaseModel):
    emails: List[str] = Field(default_factory=list)


class ResolvedLeadItem(BaseModel):
    id: int
    company_name: str
    email: Optional[str] = None
    contact_email: Optional[str] = None
    display_name: Optional[str] = None
    created: bool = False


class ResolveRecipientsResponse(BaseModel):
    leads: List[ResolvedLeadItem]
    unmatched: List[str]


class EnsureRecipientInput(BaseModel):
    email: str
    display_name: str = Field(default="", max_length=200)


class EnsureRecipientsRequest(BaseModel):
    recipients: List[EnsureRecipientInput] = Field(..., min_length=1, max_length=50)


class EnsureRecipientsResponse(BaseModel):
    leads: List[ResolvedLeadItem]


class EmailCampaignResponse(_CampaignDateOutput):
    id: int
    name: str
    status: str
    lead_filter: Dict
    send_window_start: Optional[time] = None
    send_window_end: Optional[time] = None
    timezone: str
    max_per_day: int
    sender_ids: List[int] = Field(default_factory=list)
    notes: Optional[str] = None
    scheduled_start_at: Optional[datetime] = None
    scheduled_end_at: Optional[datetime] = None
    auto_activate: bool = True
    planned_via: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    steps: List[CampaignStepResponse] = Field(default_factory=list)
    stats: Optional[Dict] = None

    model_config = {"from_attributes": True}


class EmailSenderCreate(BaseModel):
    from_email: str
    from_name: str = ""
    provider: str = "ses"
    daily_limit: int = 50
    signature_html: Optional[str] = None
    signature_label: Optional[str] = None


class EmailSenderUpdate(BaseModel):
    from_name: Optional[str] = None
    daily_limit: Optional[int] = None
    is_active: Optional[bool] = None
    signature_html: Optional[str] = None
    signature_label: Optional[str] = None


class EmailSenderResponse(BaseModel):
    id: int
    from_email: str
    from_name: str
    provider: str
    daily_limit: int
    warmup_status: str
    is_active: bool
    signature_html: Optional[str] = None
    signature_label: Optional[str] = None
    has_signature: bool = False
    created_at: datetime

    model_config = {"from_attributes": True}

    @classmethod
    def from_model(cls, sender) -> "EmailSenderResponse":
        sig = (sender.signature_html or "").strip()
        return cls(
            id=sender.id,
            from_email=sender.from_email,
            from_name=sender.from_name,
            provider=sender.provider,
            daily_limit=sender.daily_limit,
            warmup_status=sender.warmup_status,
            is_active=sender.is_active,
            signature_html=sender.signature_html,
            signature_label=sender.signature_label,
            has_signature=bool(sig),
            created_at=sender.created_at,
        )
