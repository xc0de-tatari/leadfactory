"""Enterprise Identity & Team."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field


class AuthConfigResponse(BaseModel):
    auth_mode: str
    supabase_url: Optional[str] = None
    supabase_anon_key: Optional[str] = None


class TenantMembershipInfo(BaseModel):
    slug: str
    name: str
    role: str


class AuthMeResponse(BaseModel):
    auth_mode: str
    user_id: Optional[str] = None
    email: Optional[str] = None
    tenant: TenantMembershipInfo
    tenants: List[TenantMembershipInfo] = Field(default_factory=list)


class AuthBootstrapResponse(BaseModel):
    auth_mode: str
    user_id: str
    email: Optional[str] = None
    needs_registration: bool = False
    tenant: Optional[TenantMembershipInfo] = None
    tenants: List[TenantMembershipInfo] = Field(default_factory=list)


class AuthRegisterRequest(BaseModel):
    company_name: str = Field(..., min_length=2, max_length=200)
    display_name: Optional[str] = Field(None, max_length=200)


class AuthRegisterResponse(BaseModel):
    tenant: TenantMembershipInfo
    message: str = "Workspace erstellt"


class TeamMemberItem(BaseModel):
    id: str
    user_id: str
    email: Optional[str] = None
    display_name: str
    role: str
    created_at: datetime
    is_self: bool = False


class TeamMemberListResponse(BaseModel):
    items: List[TeamMemberItem]


class TeamMemberInviteRequest(BaseModel):
    email: EmailStr
    role: str = Field(default="member", pattern="^(owner|admin|member)$")
    display_name: Optional[str] = Field(None, max_length=200)


class TeamMemberUpdateRequest(BaseModel):
    role: Optional[str] = Field(None, pattern="^(owner|admin|member)$")
    display_name: Optional[str] = Field(None, max_length=200)


class TeamMemberInviteResponse(BaseModel):
    member: TeamMemberItem
    invited: bool = False
