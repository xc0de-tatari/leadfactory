import enum
import uuid
from datetime import datetime
from typing import Dict, List, Optional

from sqlalchemy import JSON, DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.pg_enum import pg_enum


class DomainVerificationStatus(str, enum.Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    FAILED = "failed"


class EmailSendingDomain(Base):
    """Vom Mandanten verifizierte Versand-Domain (Resend)."""

    __tablename__ = "email_sending_domains"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    domain: Mapped[str] = mapped_column(String(255), index=True)
    resend_domain_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    status: Mapped[DomainVerificationStatus] = mapped_column(
        pg_enum(DomainVerificationStatus), default=DomainVerificationStatus.PENDING, index=True
    )
    dns_records: Mapped[Optional[List]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
