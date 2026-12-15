from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class SendingDomainCreate(BaseModel):
    domain: str = Field(..., description="z.B. out.deinefirma.de oder alte-marke.de")


class DnsRecordResponse(BaseModel):
    record: Optional[str] = None
    name: Optional[str] = None
    type: Optional[str] = None
    value: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    ttl: Optional[str] = None


class SendingDomainResponse(BaseModel):
    id: int
    domain: str
    status: str
    resend_domain_id: Optional[str] = None
    dns_records: List[dict] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DomainSetupStep(BaseModel):
    step: int
    title: str
    text: str


class DomainSetupHelpResponse(BaseModel):
    outlook_gmail_note: str
    domain_strategy: List[dict]
    recipient_note: str
    setup_overview: str
    setup_steps: List[DomainSetupStep]
    dns_required_note: str
    no_own_resend_note: str
