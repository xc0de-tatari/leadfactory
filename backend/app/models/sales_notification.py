"""In-App-Benachrichtigungen (Termine, Aufgaben, Erwähnungen)."""

import enum
import uuid
from datetime import datetime
from typing import Dict, Optional

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.pg_enum import pg_enum


class NotificationKind(str, enum.Enum):
    TASK_CREATED = "task_created"
    TASK_DUE = "task_due"
    APPOINTMENT = "appointment"
    CALL = "call"
    COMMENT_MENTION = "comment_mention"
    STAGE_CHANGED = "stage_changed"
    CAMPAIGN_REPLY = "campaign_reply"


class SalesNotification(Base):
    __tablename__ = "sales_notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), nullable=True, index=True
    )
    lead_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=True, index=True
    )
    kind: Mapped[NotificationKind] = mapped_column(pg_enum(NotificationKind), index=True)
    title: Mapped[str] = mapped_column(String(300))
    body: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    payload: Mapped[Optional[Dict]] = mapped_column(JSON, nullable=True)
    read: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
