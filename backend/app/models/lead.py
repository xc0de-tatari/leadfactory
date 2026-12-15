import enum
import uuid
from datetime import datetime
from typing import Dict, List, Optional

from sqlalchemy import Boolean, JSON, DateTime, Float, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.pg_enum import pg_enum


class LeadStatus(str, enum.Enum):
    NEW = "new"
    QUALIFIED = "qualified"
    CONTACTED = "contacted"
    WAITING = "waiting"
    CONVERTED = "converted"
    REJECTED = "rejected"
    DO_NOT_CONTACT = "do_not_contact"


# In Sales-Hub (Pipeline) — nicht in der Lead-Sammelliste
SALES_PIPELINE_STATUSES = frozenset({
    LeadStatus.WAITING,
    LeadStatus.QUALIFIED,
    LeadStatus.CONTACTED,
    LeadStatus.CONVERTED,
})


class DataSource(str, enum.Enum):
    IMPRESSUM = "impressum"
    GOOGLE_PLACES = "google_places"
    CSV_IMPORT = "csv_import"
    MANUAL = "manual"
    LINKEDIN_EXPORT = "linkedin_export"


class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )

    company_name: Mapped[str] = mapped_column(String(500), index=True)
    legal_form: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    industry: Mapped[Optional[str]] = mapped_column(String(200), nullable=True, index=True)
    nace_code: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    email: Mapped[Optional[str]] = mapped_column(String(320), nullable=True, index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    website: Mapped[Optional[str]] = mapped_column(String(500), nullable=True, index=True)
    linkedin_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    contact_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    contact_role: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    contact_email: Mapped[Optional[str]] = mapped_column(String(320), nullable=True, index=True)
    contact_email_source: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    street: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    postal_code: Mapped[Optional[str]] = mapped_column(String(10), nullable=True, index=True)
    city: Mapped[Optional[str]] = mapped_column(String(200), nullable=True, index=True)
    bundesland: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    country: Mapped[str] = mapped_column(String(100), default="Deutschland")

    employee_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    employee_range: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    revenue_estimate: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    founding_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    handelsregister_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    ust_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    geschaeftsfuehrer: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)

    source: Mapped[DataSource] = mapped_column(pg_enum(DataSource), default=DataSource.MANUAL)
    source_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    # Approval is an audited catalog decision, never inferred from import source.
    resale_approved: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    resale_license_reference: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    resale_reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    resale_reviewed_by: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    lead_score: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    status: Mapped[LeadStatus] = mapped_column(pg_enum(LeadStatus), default=LeadStatus.NEW, index=True)
    tags: Mapped[Optional[List]] = mapped_column(JSON, default=list)
    custom_fields: Mapped[Optional[Dict]] = mapped_column(JSON, default=dict)
    gdpr_legal_basis: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, index=True)
    last_enriched_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
