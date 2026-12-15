"""Benachrichtigung erledigen — ohne doppelte Timeline-Einträge."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sales import SalesAppointment, SalesTask
from app.models.sales_activity import SalesActivity
from app.models.sales_comment import SalesLeadComment
from app.models.sales_notification import NotificationKind, SalesNotification
from app.services.activity_intelligence import (
    FEEDBACK_LABELS,
    resolve_appointment_item,
    resolve_call_activity,
    resolve_task_item,
)


async def resolve_notification(
    db: AsyncSession,
    notification: SalesNotification,
    tenant_id: uuid.UUID,
    *,
    feedback: str,
    comment: Optional[str] = None,
    author_name: str = "Team",
) -> SalesNotification:
    if notification.resolved:
        return notification

    payload = dict(notification.payload or {})
    lead_id = notification.lead_id
    kind = notification.kind

    if lead_id and comment and comment.strip():
        db.add(
            SalesLeadComment(
                tenant_id=tenant_id,
                lead_id=lead_id,
                author_name=author_name,
                body=f"[Erledigt · {FEEDBACK_LABELS.get(feedback, feedback)}] {comment.strip()}",
                mentions=[],
            )
        )

    if lead_id:
        if kind == NotificationKind.CALL and payload.get("activity_id"):
            activity = await db.get(SalesActivity, int(payload["activity_id"]))
            if activity and activity.lead_id == lead_id:
                await resolve_call_activity(
                    db, tenant_id, lead_id, activity, feedback=feedback, comment=comment
                )
        elif kind in (NotificationKind.TASK_CREATED, NotificationKind.TASK_DUE) and payload.get("task_id"):
            task = await db.get(SalesTask, int(payload["task_id"]))
            if task and task.lead_id == lead_id:
                await resolve_task_item(db, tenant_id, lead_id, task, feedback=feedback, comment=comment)
        elif kind == NotificationKind.APPOINTMENT and payload.get("appointment_id"):
            appt = await db.get(SalesAppointment, int(payload["appointment_id"]))
            if appt and appt.lead_id == lead_id:
                await resolve_appointment_item(db, tenant_id, lead_id, appt, feedback=feedback, comment=comment)

    payload["resolution_feedback"] = feedback
    payload["resolution_feedback_label"] = FEEDBACK_LABELS.get(feedback, feedback)
    payload["resolved_at"] = datetime.utcnow().isoformat()
    if comment:
        payload["resolution_comment"] = comment

    notification.resolved = True
    notification.read = True
    notification.payload = payload

    await db.flush()
    return notification
