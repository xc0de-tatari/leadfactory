"""Einmalkauf B2B-Datenbanken (Landing-Shop)."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import DateTime, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.core.database import Base


class DatabaseOrderStatus(str, enum.Enum):
    PENDING_PAYMENT = "pending_payment"
    PAID = "paid"
    FULFILLING = "fulfilling"
    READY = "ready"
    FAILED = "failed"


class DatabaseOrder(Base):
    __tablename__ = "database_orders"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_number: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    customer_email: Mapped[str] = mapped_column(String(320))
    customer_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    customer_company: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    industry: Mapped[str] = mapped_column(String(120))
    bundesland: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    quantity_requested: Mapped[int] = mapped_column(Integer)
    quality_tier: Mapped[str] = mapped_column(String(32), default="basis")
    filters_json: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)

    available_count: Mapped[int] = mapped_column(Integer, default=0)
    deliver_quantity: Mapped[int] = mapped_column(Integer, default=0)
    price_eur_cents: Mapped[int] = mapped_column(Integer)

    checkout_request_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, unique=True)
    checkout_request_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    stripe_session_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(32), default=DatabaseOrderStatus.PENDING_PAYMENT.value)
    download_token: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    download_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    lead_ids_json: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    fulfillment_claim_token: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    fulfillment_lease_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    confirmation_status: Mapped[str] = mapped_column(String(24), default="pending", server_default="pending")
    confirmation_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    confirmation_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    confirmation_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confirmation_claim: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    confirmation_lease_until: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    fulfilled_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
