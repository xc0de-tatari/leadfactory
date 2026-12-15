"""Datenbank-Shop API schemas."""

from __future__ import annotations

from uuid import UUID
from typing import List, Literal, Optional
from datetime import datetime

from pydantic import BaseModel, Field, EmailStr, field_validator

from app.billing.database_shop_pricing import MIN_QUANTITY


class ShopPreviewRow(BaseModel):
    company_name: Optional[str] = None
    city: Optional[str] = None
    bundesland: Optional[str] = None
    industry: Optional[str] = None
    has_email: bool = False
    has_phone: bool = False
    lead_score: float = 0


class ShopIndustryGroup(BaseModel):
    category: str
    industries: List[str]


class ShopMetaResponse(BaseModel):
    bundeslaender: List[str]
    popular_industries: List[str]
    industry_groups: List[ShopIndustryGroup]
    all_industries: List[str]
    quantity_presets: List[int]
    min_quantity: int
    stripe_configured: bool
    quality_tiers: List[dict]
    catalog_total_leads: int = 0
    catalog_with_email: int = 0


class ShopQuoteRequest(BaseModel):
    @field_validator("industry", "bundesland", "city", mode="before")
    @classmethod
    def clean_filter(cls, value):
        if isinstance(value, str):
            value = value.strip()
            if any(ord(c) < 32 for c in value):
                raise ValueError("Steuerzeichen sind nicht erlaubt")
        return value

    industry: str = Field(..., min_length=2, max_length=120)
    bundesland: Optional[str] = Field(None, max_length=80)
    city: Optional[str] = Field(None, max_length=120)
    quantity: int = Field(500, ge=MIN_QUANTITY, le=10_000)
    quality_tier: Literal["basis", "email", "premium"] = "email"


class ShopQuoteResponse(BaseModel):
    industry: str
    bundesland: Optional[str] = None
    city: Optional[str] = None
    quality_tier: str
    quality_label: str
    quantity_requested: int
    available_count: int
    quantity_deliverable: int
    price_eur: float
    price_eur_cents: int
    per_lead_eur: float
    unit_price_eur: float
    can_checkout: bool
    shortage: bool
    preview: List[ShopPreviewRow]
    min_quantity: int
    catalog_display: str = "0"


class ShopCheckoutRequest(ShopQuoteRequest):
    checkout_request_id: UUID
    terms_version: str = Field(..., max_length=40)
    terms_accepted: bool = Field(..., strict=True)
    immediate_delivery: bool = Field(..., strict=True)
    withdrawal_acknowledged: bool = Field(..., strict=True)
    expected_price_eur_cents: Optional[int] = Field(None, ge=1)
    customer_email: EmailStr = Field(..., max_length=320)
    customer_name: Optional[str] = Field(None, max_length=200)
    customer_company: Optional[str] = Field(None, max_length=200)


class ShopCheckoutResponse(BaseModel):
    checkout_url: str
    order_number: str


class ShopOrderStatusResponse(BaseModel):
    order_number: str
    status: str
    customer_email: str
    industry: str
    bundesland: Optional[str] = None
    city: Optional[str] = None
    quality_tier: str
    quality_label: str
    quantity_deliverable: int
    price_eur: float
    download_ready: bool
    confirmation_status: str = "pending"
    download_expires_at: Optional[datetime] = None
    download_token: Optional[str] = None
    error_message: Optional[str] = None
