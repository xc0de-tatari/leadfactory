"""Konfigurierbare Outreach-Erkennungs- und Blacklist-Regeln."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.pg_enum import pg_enum


class OutreachRuleKind(str, enum.Enum):
    AUTO_REPLY = "auto_reply"
    BOUNCE = "bounce"
    BLACKLIST_EMAIL = "blacklist_email"
    BLACKLIST_DOMAIN = "blacklist_domain"


class OutreachDetectionRule(Base):
    __tablename__ = "outreach_detection_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    rule_kind: Mapped[OutreachRuleKind] = mapped_column(pg_enum(OutreachRuleKind), index=True)
    label: Mapped[str] = mapped_column(String(200))
    pattern: Mapped[str] = mapped_column(String(500))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    priority: Mapped[int] = mapped_column(Integer, default=100)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
