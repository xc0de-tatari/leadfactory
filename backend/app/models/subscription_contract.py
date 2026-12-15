"""Immutable subscription offer and declarations retained independently of tenant state."""
import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base


class SubscriptionContract(Base):
    __tablename__ = "subscription_contracts"
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey('tenants.id'), index=True)
    checkout_attempt_id: Mapped[str] = mapped_column(String(36), unique=True)
    terms_version: Mapped[str] = mapped_column(String(64))
    evidence_json: Mapped[dict] = mapped_column(JSON)
    stripe_session_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    stripe_subscription_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    confirmation_email: Mapped[Optional[str]] = mapped_column(String(320), nullable=True)
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    confirmation_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    confirmation_status: Mapped[str] = mapped_column(String(24), default='pending', server_default='pending')
    confirmation_claim: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    confirmation_attempt_started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    confirmation_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default='0')
    confirmation_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
