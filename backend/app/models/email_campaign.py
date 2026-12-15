import enum
import uuid
from datetime import datetime, time
from typing import Dict, List, Optional

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, Time, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.pg_enum import pg_enum


class CampaignStatus(str, enum.Enum):
    DRAFT = "draft"
    SCHEDULED = "scheduled"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"


class EmailSender(Base):
    """Versand-Account (SMTP/SES) — Credentials später via Env/Vault."""

    __tablename__ = "email_senders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    from_email: Mapped[str] = mapped_column(String(320))
    from_name: Mapped[str] = mapped_column(String(200), default="")
    provider: Mapped[str] = mapped_column(String(32), default="ses")
    daily_limit: Mapped[int] = mapped_column(Integer, default=50)
    warmup_status: Mapped[str] = mapped_column(String(32), default="cold")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    signature_html: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    signature_label: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class EmailCampaign(Base):
    __tablename__ = "email_campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(300))
    status: Mapped[CampaignStatus] = mapped_column(
        pg_enum(CampaignStatus), default=CampaignStatus.DRAFT, index=True
    )
    lead_filter: Mapped[Optional[Dict]] = mapped_column(JSON, default=dict)
    send_window_start: Mapped[Optional[time]] = mapped_column(Time, nullable=True)
    send_window_end: Mapped[Optional[time]] = mapped_column(Time, nullable=True)
    timezone: Mapped[str] = mapped_column(String(64), default="Europe/Berlin")
    max_per_day: Mapped[int] = mapped_column(Integer, default=100)
    sender_ids: Mapped[Optional[List]] = mapped_column(JSON, default=list)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    scheduled_start_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, index=True)
    scheduled_end_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    auto_activate: Mapped[bool] = mapped_column(Boolean, default=True)
    planned_via: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    steps: Mapped[List["EmailCampaignStep"]] = relationship(
        "EmailCampaignStep",
        back_populates="campaign",
        cascade="all, delete-orphan",
        order_by="EmailCampaignStep.step_order",
    )


class EmailCampaignStep(Base):
    __tablename__ = "email_campaign_steps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("email_campaigns.id", ondelete="CASCADE"), index=True
    )
    step_order: Mapped[int] = mapped_column(Integer, default=1)
    delay_days: Mapped[int] = mapped_column(Integer, default=0)
    subject: Mapped[str] = mapped_column(String(500))
    body_html: Mapped[str] = mapped_column(Text, default="")
    body_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    campaign: Mapped["EmailCampaign"] = relationship("EmailCampaign", back_populates="steps")
