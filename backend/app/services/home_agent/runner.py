"""Agent-Schrittmaschine."""

from __future__ import annotations

import uuid
from typing import Any, Dict, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.home_agent import (
    AgentSessionResponse,
    AgentStepUI,
    HomeTaskStepField,
)
from app.services.campaign_content_builder import build_campaign_preview_summary
from app.services.home_agent.executor import execute_task
from app.services.home_agent.session_store import AgentSession, get_session
from app.services.home_agent.task_registry import TASKS, AgentTaskDef, TaskStep, get_task


def _step_to_ui(step: TaskStep, *, result_message: Optional[str] = None) -> AgentStepUI:
    if result_message:
        return AgentStepUI(type="result", prompt=result_message)
    return AgentStepUI(
        type=step.type if step.type != "execute" else "message",
        prompt=step.prompt,
        fields=[
            HomeTaskStepField(
                key=f.key,
                label=f.label,
                input_type=f.input_type,  # type: ignore
                placeholder=f.placeholder or None,
                choices=f.choices,
                required=f.required,
            )
            for f in step.fields
        ],
        choices=list(step.choices),
        hint=step.hint or None,
    )


def _effective_steps(task: AgentTaskDef) -> list[TaskStep]:
    """Stadt-Filter-Schritt überspringen, wenn nicht gewählt."""
    return task.steps


def _should_skip_step(session: AgentSession, step: TaskStep) -> bool:
    if step.id == "city_filter":
        aud = str(session.slots.get("audience") or "")
        if "Stadt" not in aud:
            return True
    mode = str(session.slots.get("start_mode") or "")
    if step.id == "scheduled_at" and "Geplant" not in mode:
        return True
    if session.task_id == "campaign_setup":
        if step.id == "logo_url":
            logo = str(session.slots.get("logo_choice") or "")
            if "Logo" not in logo or "Kein" in logo:
                return True
        n = 1
        sc = str(session.slots.get("step_count") or "")
        if "3" in sc:
            n = 3
        elif "2" in sc:
            n = 2
        if step.id in ("subject_step2", "body_step2") and n < 2:
            return True
        if step.id in ("subject_step3", "body_step3") and n < 3:
            return True
    return False


def _step_prompt(session: AgentSession, step: TaskStep) -> str:
    if session.task_id == "campaign_setup" and step.id == "confirm":
        return (
            f"{step.prompt}\n\n"
            f"—— Vorschau ——\n{build_campaign_preview_summary(session.slots)}"
        )
    return step.prompt


async def build_session_response(
    db: AsyncSession,
    session: AgentSession,
) -> AgentSessionResponse:
    task = get_task(session.task_id)
    if not task:
        raise ValueError("Task nicht gefunden")

    steps = _effective_steps(task)
    step_total = len([s for s in steps if s.type != "message" or s.id == "intro"])

    while session.step_index < len(steps):
        step = steps[session.step_index]
        if _should_skip_step(session, step):
            session.step_index += 1
            continue
        if step.type == "execute":
            result = await execute_task(db, session.tenant_id, task, session.slots)
            session.result = result
            session.status = "completed"
            nav = result.get("navigate_to") or task.navigate_on_complete
            return AgentSessionResponse(
                session_id=session.id,
                task_id=task.id,
                task_title=task.title,
                status="completed",
                step_index=session.step_index,
                step_total=step_total,
                ui=AgentStepUI(
                    type="result",
                    prompt=str(result.get("message") or "Fertig."),
                ),
                slots=dict(session.slots),
                navigate_to=nav,
                result=result,
            )
        ui_type = step.type
        if step.type == "message":
            session.step_index += 1
            continue
        return AgentSessionResponse(
            session_id=session.id,
            task_id=task.id,
            task_title=task.title,
            status=session.status,
            step_index=session.step_index,
            step_total=step_total,
            ui=AgentStepUI(
                type=ui_type,  # type: ignore
                prompt=_step_prompt(session, step),
                fields=[
                    HomeTaskStepField(
                        key=f.key,
                        label=f.label,
                        input_type=f.input_type,  # type: ignore
                        placeholder=f.placeholder or None,
                        choices=f.choices,
                        required=f.required,
                    )
                    for f in step.fields
                ],
                choices=list(step.choices),
                hint=step.hint or None,
            ),
            slots=dict(session.slots),
        )

    session.status = "completed"
    return AgentSessionResponse(
        session_id=session.id,
        task_id=task.id,
        task_title=task.title,
        status="completed",
        step_index=session.step_index,
        step_total=step_total,
        ui=AgentStepUI(type="result", prompt="Task abgeschlossen."),
        slots=dict(session.slots),
    )


async def advance_session(
    db: AsyncSession,
    session: AgentSession,
    *,
    field: Optional[str] = None,
    value: Optional[Any] = None,
    values: Optional[Dict[str, Any]] = None,
    confirmed: Optional[bool] = None,
    choice: Optional[str] = None,
) -> AgentSessionResponse:
    task = get_task(session.task_id)
    if not task or session.status != "active":
        raise ValueError("Session ungültig")

    steps = _effective_steps(task)
    if session.step_index >= len(steps):
        return await build_session_response(db, session)

    step = steps[session.step_index]
    while _should_skip_step(session, step):
        session.step_index += 1
        if session.step_index >= len(steps):
            return await build_session_response(db, session)
        step = steps[session.step_index]

    if step.type == "message":
        session.step_index += 1
        return await build_session_response(db, session)

    if step.type == "confirm":
        if not confirmed:
            session.status = "cancelled"
            return AgentSessionResponse(
                session_id=session.id,
                task_id=task.id,
                task_title=task.title,
                status="cancelled",
                step_index=session.step_index,
                step_total=len(steps),
                ui=AgentStepUI(type="result", prompt="Abgebrochen — kein Problem, jederzeit neu starten."),
                slots=dict(session.slots),
            )
        session.step_index += 1
        return await build_session_response(db, session)

    if step.type == "choice":
        if not choice:
            raise ValueError("Bitte eine Option wählen")
        session.slots[step.id] = choice
        if step.id == "max_results":
            session.slots["max_results"] = int(choice)
        session.slots[step.id] = choice
        session.step_index += 1
        return await build_session_response(db, session)

    if step.type == "ask":
        if values:
            for k, v in values.items():
                session.slots[k] = (v.strip() if isinstance(v, str) else v)
            for f in step.fields:
                if f.required and not str(session.slots.get(f.key) or "").strip():
                    raise ValueError(f"„{f.label}“ ist Pflicht")
        else:
            key = field or (step.fields[0].key if step.fields else None)
            if not key:
                raise ValueError("Feld fehlt")
            val = (value or "").strip() if isinstance(value, str) else value
            fld = next((f for f in step.fields if f.key == key), None)
            if fld and fld.required and not val:
                raise ValueError(f"„{fld.label}“ ist Pflicht")
            session.slots[key] = val
        session.step_index += 1
        return await build_session_response(db, session)

    session.step_index += 1
    return await build_session_response(db, session)
