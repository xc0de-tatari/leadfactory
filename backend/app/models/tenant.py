"""Multi-tenant SaaS: Mandanten und Mitgliedschaften (Supabase Auth user_id)."""
import enum
import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, JSON, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.pg_enum import pg_enum


class TenantRole(str, enum.Enum):
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    plan_slug: Mapped[str] = mapped_column(String(32), default="pending", server_default="pending")
    billing_active: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    billing_period_start: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    discover_used: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    mails_sent_period: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    bonus_discover_credits: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    bonus_mail_credits: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    welcome_credits_granted: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    trial_ends_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    stripe_customer_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    stripe_subscription_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, unique=True)
    stripe_subscription_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    subscription_period_end: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    checkout_attempt_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    checkout_plan_slug: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    checkout_request_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    checkout_session_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    checkout_attempt_started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    members: Mapped[list["TenantMember"]] = relationship(back_populates="tenant")


class TenantMember(Base):
    __tablename__ = "tenant_members"
    __table_args__ = (UniqueConstraint("tenant_id", "user_id", name="uq_tenant_member"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    role: Mapped[TenantRole] = mapped_column(pg_enum(TenantRole), default=TenantRole.MEMBER)
    email: Mapped[Optional[str]] = mapped_column(String(320), nullable=True)
    display_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    tenant: Mapped["Tenant"] = relationship(back_populates="members")
