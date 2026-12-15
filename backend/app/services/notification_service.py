"""Sales-Benachrichtigungen."""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sales_notification import NotificationKind, SalesNotification


async def create_notification(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    *,
    kind: NotificationKind,
    title: str,
    body: Optional[str] = None,
    lead_id: Optional[int] = None,
    user_id: Optional[uuid.UUID] = None,
    payload: Optional[Dict[str, Any]] = None,
) -> SalesNotification:
    row = SalesNotification(
        tenant_id=tenant_id,
        user_id=user_id,
        lead_id=lead_id,
        kind=kind,
        title=title,
        body=body,
        payload=payload or {},
        read=False,
    )
    db.add(row)
    await db.flush()
    return row


async def notify_team(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    *,
    kind: NotificationKind,
    title: str,
    body: Optional[str] = None,
    lead_id: Optional[int] = None,
    payload: Optional[Dict[str, Any]] = None,
    user_ids: Optional[List[uuid.UUID]] = None,
) -> None:
    """Broadcast oder pro User."""
    if user_ids:
        for uid in user_ids:
            await create_notification(
                db,
                tenant_id,
                kind=kind,
                title=title,
                body=body,
                lead_id=lead_id,
                user_id=uid,
                payload=payload,
            )
    else:
        await create_notification(
            db,
            tenant_id,
            kind=kind,
            title=title,
            body=body,
            lead_id=lead_id,
            payload=payload,
        )
