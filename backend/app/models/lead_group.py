"""Lead-Gruppen (Ordner) — manuelle Auswahl + gespeicherte Filter."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Dict, List, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class LeadGroup(Base):
    __tablename__ = "lead_groups"
    __table_args__ = (UniqueConstraint("tenant_id", "name", name="uq_lead_group_tenant_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    saved_filter: Mapped[Optional[Dict]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    members: Mapped[List["LeadGroupMember"]] = relationship(
        "LeadGroupMember", back_populates="group", cascade="all, delete-orphan"
    )


class LeadGroupMember(Base):
    __tablename__ = "lead_group_members"
    __table_args__ = (UniqueConstraint("group_id", "lead_id", name="uq_lead_group_member"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE")
    )
    group_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("lead_groups.id", ondelete="CASCADE"), index=True
    )
    lead_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("leads.id", ondelete="CASCADE"), index=True
    )
    added_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    group: Mapped["LeadGroup"] = relationship("LeadGroup", back_populates="members")
