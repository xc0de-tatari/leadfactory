from typing import List, Optional

from pydantic import BaseModel, Field


class WorkspaceCompanyUpdate(BaseModel):
    company_name: Optional[str] = Field(None, max_length=500)
    company_email: Optional[str] = Field(None, max_length=320)
    company_phone: Optional[str] = Field(None, max_length=50)
    company_street: Optional[str] = Field(None, max_length=300)
    company_postal_code: Optional[str] = Field(None, max_length=20)
    company_city: Optional[str] = Field(None, max_length=200)
    company_country: Optional[str] = Field(None, max_length=100)
    auto_blacklist_on_auto_reply: Optional[bool] = None
    auto_blacklist_on_bounce: Optional[bool] = None
    default_sender_id: Optional[int] = None


class OwnerProfileUpdate(BaseModel):
    display_name: Optional[str] = Field(None, max_length=200)
    avatar_url: Optional[str] = Field(None, max_length=1000)


class OutreachRuleCreate(BaseModel):
    rule_kind: str = Field(..., pattern="^(auto_reply|bounce|blacklist_email|blacklist_domain)$")
    label: str = Field(..., min_length=1, max_length=200)
    pattern: str = Field(..., min_length=1, max_length=500)
    enabled: bool = True
    priority: int = 100


class OutreachRuleUpdate(BaseModel):
    label: Optional[str] = Field(None, max_length=200)
    pattern: Optional[str] = Field(None, max_length=500)
    enabled: Optional[bool] = None
    priority: Optional[int] = None


class OutreachRuleResponse(BaseModel):
    id: int
    rule_kind: str
    label: str
    pattern: str
    enabled: bool
    priority: int


class SuppressionListItem(BaseModel):
    id: int
    email: str
    reason: str
    note: Optional[str] = None
    detected_at: str
    lead_id: Optional[int] = None


class SuppressionCreate(BaseModel):
    email: str = Field(..., min_length=3, max_length=320)
    note: Optional[str] = Field(None, max_length=500)


class WorkspaceSettingsBundle(BaseModel):
    tenant_slug: str
    tenant_name: str
    workspace: dict
    owner: dict
    rules: List[OutreachRuleResponse]
    sending_domains: List[dict]
    senders: List[dict]
    suppression_count: int
