"""Direkt Aufgabe, Termin oder Anruf-Aktivität erledigen / ausblenden."""

from __future__ import annotations

import uuid
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sales import SalesAppointment, SalesTask
from app.models.sales_activity import ActivityType, SalesActivity
from app.models.sales_notification import SalesNotification
from app.services.activity_intelligence import (
    dismiss_activity,
    resolve_appointment_item,
    resolve_call_activity,
    resolve_task_item,
)
from sqlalchemy import select


async def _resolve_notifications_for_item(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    lead_id: int,
    *,
    task_id: Optional[int] = None,
    appointment_id: Optional[int] = None,
    activity_id: Optional[int] = None,
    feedback: str,
    comment: Optional[str],
    author_name: str,
) -> None:
    q = select(SalesNotification).where(
        SalesNotification.tenant_id == tenant_id,
        SalesNotification.lead_id == lead_id,
        SalesNotification.resolved.is_(False),
    )
    result = await db.execute(q)
    for n in result.scalars().all():
        payload = n.payload or {}
        match = False
        if task_id and payload.get("task_id") == task_id:
            match = True
        if appointment_id and payload.get("appointment_id") == appointment_id:
            match = True
        if activity_id and payload.get("activity_id") == activity_id:
            match = True
        if match:
            n.resolved = True
            n.read = True
            p = dict(payload)
            p["resolution_feedback"] = feedback
            n.payload = p


async def resolve_sales_item(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    lead_id: int,
    item_type: str,
    item_id: int,
    *,
    feedback: str,
    comment: Optional[str] = None,
    author_name: str = "Team",
) -> dict:
    if item_type == "task":
        task = await db.get(SalesTask, item_id)
        if not task or task.lead_id != lead_id:
            raise ValueError("Aufgabe nicht gefunden")
        await resolve_task_item(db, tenant_id, lead_id, task, feedback=feedback, comment=comment)
        await _resolve_notifications_for_item(
            db, tenant_id, lead_id,
            task_id=task.id, feedback=feedback, comment=comment, author_name=author_name,
        )
        return {"item_type": "task", "item_id": task.id, "status": "done", "action": "resolved"}

    if item_type == "appointment":
        appt = await db.get(SalesAppointment, item_id)
        if not appt or appt.lead_id != lead_id:
            raise ValueError("Termin nicht gefunden")
        await resolve_appointment_item(db, tenant_id, lead_id, appt, feedback=feedback, comment=comment)
        await _resolve_notifications_for_item(
            db, tenant_id, lead_id,
            appointment_id=appt.id, feedback=feedback, comment=comment, author_name=author_name,
        )
        return {"item_type": "appointment", "item_id": appt.id, "status": "completed", "action": "resolved"}

    if item_type == "call":
        activity = await db.get(SalesActivity, item_id)
        if not activity or activity.lead_id != lead_id or activity.tenant_id != tenant_id:
            raise ValueError("Anruf-Aktivität nicht gefunden")
        if activity.activity_type != ActivityType.CALL:
            raise ValueError("Keine Anruf-Aktivität")
        await resolve_call_activity(
            db, tenant_id, lead_id, activity, feedback=feedback, comment=comment
        )
        await _resolve_notifications_for_item(
            db, tenant_id, lead_id,
            task_id=activity.payload.get("task_id") if activity.payload else None,
            activity_id=activity.id,
            feedback=feedback, comment=comment, author_name=author_name,
        )
        return {
            "item_type": "call",
            "item_id": activity.id,
            "status": "resolved",
            "title": activity.title,
            "action": "resolved",
        }

    raise ValueError(f"Unbekannter Typ: {item_type}")


async def dismiss_sales_item(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    lead_id: int,
    item_type: str,
    item_id: int,
) -> dict:
    if item_type == "call":
        activity = await db.get(SalesActivity, item_id)
        if not activity or activity.lead_id != lead_id or activity.tenant_id != tenant_id:
            raise ValueError("Eintrag nicht gefunden")
        await dismiss_activity(activity)
        await db.flush()
        return {"item_type": "call", "item_id": item_id, "action": "dismissed"}

    if item_type == "task":
        task = await db.get(SalesTask, item_id)
        if not task or task.lead_id != lead_id:
            raise ValueError("Aufgabe nicht gefunden")
        from app.services.activity_intelligence import _find_activity_for_task

        act = await _find_activity_for_task(db, tenant_id, task.id)
        if act:
            await dismiss_activity(act)
        await db.flush()
        return {"item_type": "task", "item_id": item_id, "action": "dismissed"}

    if item_type == "appointment":
        appt = await db.get(SalesAppointment, item_id)
        if not appt or appt.lead_id != lead_id:
            raise ValueError("Termin nicht gefunden")
        from app.services.activity_intelligence import _find_activity_for_appointment

        act = await _find_activity_for_appointment(db, tenant_id, appt.id)
        if act:
            await dismiss_activity(act)
        await db.flush()
        return {"item_type": "appointment", "item_id": item_id, "action": "dismissed"}

    raise ValueError(f"Unbekannter Typ: {item_type}")
