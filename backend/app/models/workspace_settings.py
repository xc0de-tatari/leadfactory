"""Workspace-Profil & Unternehmensdaten pro Mandant."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class TenantWorkspaceSettings(Base):
    __tablename__ = "tenant_workspace_settings"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), primary_key=True
    )
    owner_display_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    owner_avatar_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    company_name: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    company_email: Mapped[Optional[str]] = mapped_column(String(320), nullable=True)
    company_phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    company_street: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    company_postal_code: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    company_city: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    company_country: Mapped[str] = mapped_column(String(100), default="Deutschland")
    auto_blacklist_on_auto_reply: Mapped[bool] = mapped_column(Boolean, default=True)
    auto_blacklist_on_bounce: Mapped[bool] = mapped_column(Boolean, default=True)
    default_sender_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("email_senders.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
