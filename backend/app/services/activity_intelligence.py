"""Intelligente Historie: ein Eintrag aktualisieren, kein Spam — Ausblenden nach Erledigung."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sales import AppointmentStatus, SalesAppointment, SalesTask, TaskStatus
from app.models.sales_activity import ActivityType, SalesActivity
from app.services.activity_service import log_activity

FEEDBACK_LABELS = {
    "completed": "Erledigt",
    "no_answer": "Kein Ergebnis",
    "rescheduled": "Verschoben",
    "not_needed": "Nicht mehr nötig",
    "cancelled": "Abgebrochen",
    "no_show": "Nicht erschienen",
    "held": "Stattgefunden",
    "callback_done": "Rückruf durchgeführt",
}

CALL_TITLE_BY_FEEDBACK = {
    "callback_done": "Anruf: Rückruf durchgeführt",
    "completed": "Anruf: Erreicht",
    "no_answer": "Anruf: Kein Ergebnis",
    "rescheduled": "Anruf: Rückruf verschoben",
    "not_needed": "Anruf: Erledigt",
}


def _payload(row: SalesActivity) -> Dict[str, Any]:
    return dict(row.payload or {})


def _merge_payload(row: SalesActivity, **updates: Any) -> None:
    p = _payload(row)
    p.update(updates)
    row.payload = p


async def _find_activity_for_task(db: AsyncSession, tenant_id: uuid.UUID, task_id: int) -> Optional[SalesActivity]:
    result = await db.execute(
        select(SalesActivity).where(
            SalesActivity.tenant_id == tenant_id,
            SalesActivity.activity_type == ActivityType.TASK_CREATED,
        )
    )
    for act in result.scalars().all():
        if (_payload(act).get("task_id")) == task_id:
            return act
    return None


async def _find_activity_for_appointment(
    db: AsyncSession, tenant_id: uuid.UUID, appointment_id: int
) -> Optional[SalesActivity]:
    result = await db.execute(
        select(SalesActivity).where(
            SalesActivity.tenant_id == tenant_id,
            SalesActivity.activity_type == ActivityType.APPOINTMENT,
        )
    )
    for act in result.scalars().all():
        if (_payload(act).get("appointment_id")) == appointment_id:
            return act
    return None


async def mark_activity_resolved(
    activity: SalesActivity,
    feedback: str,
    comment: Optional[str] = None,
    *,
    preserve_title: bool = False,
) -> None:
    label = FEEDBACK_LABELS.get(feedback, feedback)
    _merge_payload(
        activity,
        resolved=True,
        resolution_feedback=feedback,
        resolution_label=label,
        resolved_at=datetime.utcnow().isoformat(),
    )
    if activity.activity_type == ActivityType.CALL and not preserve_title:
        activity.title = CALL_TITLE_BY_FEEDBACK.get(feedback, f"Anruf: {label}")
    elif activity.activity_type == ActivityType.TASK_CREATED:
        activity.title = f"Erledigt: {activity.title.replace('Aufgabe: ', '')}"
    elif activity.activity_type == ActivityType.APPOINTMENT:
        activity.title = f"Erledigt: {activity.title.replace('Termin: ', '')}"
    if comment and comment.strip():
        activity.body = comment.strip()


async def dismiss_activity(activity: SalesActivity) -> None:
    p = _payload(activity)
    if not p.get("resolved"):
        raise ValueError("Nur erledigte Einträge können ausgeblendet werden")
    _merge_payload(activity, dismissed=True, dismissed_at=datetime.utcnow().isoformat())


async def resolve_call_activity(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    lead_id: int,
    activity: SalesActivity,
    *,
    feedback: str,
    comment: Optional[str] = None,
) -> SalesActivity:
    keep_title = (
        feedback == "callback_done"
        and ("vereinbart" in (activity.title or "").lower() or _payload(activity).get("outcome") == "callback")
    )
    await mark_activity_resolved(activity, feedback, comment, preserve_title=keep_title)

    if feedback == "callback_done":
        follow_body = comment.strip() if comment and comment.strip() else activity.body
        follow = await log_activity(
            db,
            tenant_id,
            lead_id,
            ActivityType.CALL,
            "Anruf: Rückruf durchgeführt",
            body=follow_body,
            payload={
                "outcome": "callback_done",
                "follows_activity_id": activity.id,
            },
        )
        await mark_activity_resolved(follow, "callback_done", follow_body, preserve_title=True)

    task_id = _payload(activity).get("task_id")
    if task_id:
        task = await db.get(SalesTask, int(task_id))
        if task and task.lead_id == lead_id:
            task.status = TaskStatus.DONE
    await db.flush()
    return activity


async def resolve_task_item(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    lead_id: int,
    task: SalesTask,
    *,
    feedback: str,
    comment: Optional[str] = None,
) -> None:
    if task.status != TaskStatus.DONE:
        task.status = TaskStatus.DONE
    act = await _find_activity_for_task(db, tenant_id, task.id)
    if act and act.lead_id == lead_id:
        await mark_activity_resolved(act, feedback, comment)
    await db.flush()


async def resolve_appointment_item(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    lead_id: int,
    appt: SalesAppointment,
    *,
    feedback: str,
    comment: Optional[str] = None,
) -> None:
    appt.status = AppointmentStatus.COMPLETED
    act = await _find_activity_for_appointment(db, tenant_id, appt.id)
    if act and act.lead_id == lead_id:
        await mark_activity_resolved(act, feedback, comment)
    await db.flush()
