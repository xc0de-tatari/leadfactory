import enum
import uuid
from datetime import datetime
from typing import Dict, List, Optional

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.pg_enum import pg_enum


class EnrollmentStatus(str, enum.Enum):
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    BOUNCED = "bounced"
    UNSUBSCRIBED = "unsubscribed"
    SKIPPED = "skipped"


class OutboxStatus(str, enum.Enum):
    PENDING = "pending"
    SENDING = "sending"
    SENT = "sent"
    FAILED = "failed"
    CANCELLED = "cancelled"


class EmailCampaignEnrollment(Base):
    __tablename__ = "email_campaign_enrollments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    campaign_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("email_campaigns.id", ondelete="CASCADE"), index=True
    )
    lead_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("leads.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[EnrollmentStatus] = mapped_column(
        pg_enum(EnrollmentStatus), default=EnrollmentStatus.ACTIVE, index=True
    )
    current_step_order: Mapped[int] = mapped_column(Integer, default=1)
    enrolled_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    next_send_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, index=True)
    last_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    sender_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("email_senders.id", ondelete="SET NULL"), nullable=True
    )
    open_score: Mapped[float] = mapped_column(default=0.0)
    auto_reply_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    replied_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    blacklisted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class EmailOutbox(Base):
    __tablename__ = "email_outbox"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    campaign_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("email_campaigns.id", ondelete="CASCADE"), index=True
    )
    enrollment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("email_campaign_enrollments.id", ondelete="CASCADE"), index=True
    )
    lead_id: Mapped[int] = mapped_column(Integer, ForeignKey("leads.id", ondelete="CASCADE"), index=True)
    step_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("email_campaign_steps.id", ondelete="CASCADE"), index=True
    )
    sender_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("email_senders.id", ondelete="SET NULL"), nullable=True
    )
    to_email: Mapped[str] = mapped_column(String(320))
    subject: Mapped[str] = mapped_column(String(500))
    body_html: Mapped[str] = mapped_column(Text)
    body_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    merge_snapshot: Mapped[Optional[Dict]] = mapped_column(JSON, nullable=True)
    status: Mapped[OutboxStatus] = mapped_column(
        pg_enum(OutboxStatus), default=OutboxStatus.PENDING, index=True
    )
    scheduled_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class EmailSenderDailyUsage(Base):
    __tablename__ = "email_sender_daily_usage"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sender_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("email_senders.id", ondelete="CASCADE"), index=True
    )
    usage_date: Mapped[str] = mapped_column(String(10), index=True)
    sent_count: Mapped[int] = mapped_column(Integer, default=0)
