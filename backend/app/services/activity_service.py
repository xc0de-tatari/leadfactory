"""Sales activity timeline — zentrale Historie pro Lead."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sales_activity import ActivityType, SalesActivity


async def log_activity(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    lead_id: int,
    activity_type: ActivityType,
    title: str,
    *,
    body: Optional[str] = None,
    payload: Optional[Dict[str, Any]] = None,
    occurred_at: Optional[datetime] = None,
) -> SalesActivity:
    row = SalesActivity(
        tenant_id=tenant_id,
        lead_id=lead_id,
        activity_type=activity_type,
        title=title,
        body=body,
        payload=payload or {},
        occurred_at=occurred_at or datetime.utcnow(),
    )
    db.add(row)
    await db.flush()
    return row
