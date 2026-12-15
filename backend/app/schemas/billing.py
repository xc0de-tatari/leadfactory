from typing import List, Optional

from pydantic import BaseModel, Field


class PlanPublicItem(BaseModel):
    slug: str
    label: str
    price_eur_month: int
    discover_per_month: int
    mails_per_month: int
    welcome_bonus_discover: int
    welcome_bonus_mails: int
    max_users: int
    tagline: str
    featured: bool = False
    badge: Optional[str] = None


class PlansPublicResponse(BaseModel):
    plans: List[PlanPublicItem]
    payment_required: bool = True


class BillingUsageResponse(BaseModel):
    billing_active: bool
    subscription_status: str = "none"
    can_manage_billing: bool = False
    has_billing_customer: bool = False
    plan_slug: str
    effective_plan_slug: str
    plan_label: str
    price_eur_month: int
    billing_period_start: Optional[str] = None
    period_ends_label: str = ""
    discover_used: int
    discover_limit: int
    discover_monthly_remaining: int = 0
    bonus_discover_remaining: int = 0
    discover_total_remaining: int = 0
    mails_sent: int
    mails_limit: int
    mails_monthly_remaining: int = 0
    bonus_mails_remaining: int = 0
    mails_total_remaining: int = 0
    max_users: int
    welcome_bonus_discover: int = 0
    welcome_bonus_mails: int = 0


class CheckoutRequest(BaseModel):
    terms_version: str = Field(..., max_length=64)
    terms_accepted: bool = Field(..., strict=True)
    early_service_requested: bool = Field(..., strict=True)
    plan_slug: str = Field(..., pattern="^(starter|growth|agency)$")


class CheckoutResponse(BaseModel):
    checkout_url: str


class DevActivateRequest(BaseModel):
    plan_slug: str = Field(..., pattern="^(starter|growth|agency)$")


class SyncCheckoutRequest(BaseModel):
    session_id: str = Field(..., min_length=8, max_length=256)
