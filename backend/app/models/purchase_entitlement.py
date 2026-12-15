"""A purchase can be assigned to exactly one workspace."""
import uuid
from datetime import datetime
from sqlalchemy import DateTime, ForeignKey, Integer, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base


class PurchaseEntitlement(Base):
    __tablename__ = "purchase_entitlements"
    order_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("database_orders.id"), primary_key=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("tenants.id"), index=True)
    claimed_by: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True))
    group_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("lead_groups.id", ondelete="SET NULL"), nullable=True)
    imported_count: Mapped[int] = mapped_column(Integer)
    duplicate_count: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
