"""Received cancellation declarations, independent of subscription mutations."""
import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import DateTime, JSON, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base


class CancellationRequest(Base):
    __tablename__ = 'cancellation_requests'
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    payload_hash: Mapped[str] = mapped_column(String(64))
    payload_json: Mapped[dict] = mapped_column(JSON)
    email_hash: Mapped[str] = mapped_column(String(64), index=True)
    network_hash: Mapped[str] = mapped_column(String(64), index=True)
    received_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    receipt_text: Mapped[str] = mapped_column(Text)
    handling_status: Mapped[str] = mapped_column(String(24), default='received', server_default='received')
    customer_email_status: Mapped[str] = mapped_column(String(24), default='pending', server_default='pending')
    operator_email_status: Mapped[str] = mapped_column(String(24), default='pending', server_default='pending')
    customer_email_started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    operator_email_started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    resolution_email_status: Mapped[str] = mapped_column(String(24), default='pending', server_default='pending')
    resolution_email_started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    customer_email_claim: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    operator_email_claim: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    resolution_email_claim: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    resolution_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
