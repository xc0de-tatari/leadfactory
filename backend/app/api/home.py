"""Home Control Panel — Kontext, Wetter, KI-Joystick."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.tenant import TenantContext, get_tenant_context
from app.schemas.home_agent import (
    AgentAdvanceRequest,
    AgentPolishRequest,
    AgentPolishResponse,
    AgentSessionResponse,
    AgentStartRequest,
    HomeContextResponse,
    HomeUpcomingResponse,
    HomeTaskInfo,
    HomeTaskListResponse,
    HomeWeatherResponse,
)
from app.services.home_agent.openai_helper import polish_with_openai
from app.services.home_agent.runner import advance_session, build_session_response
from app.services.home_agent.session_store import cancel_session, create_session, get_session
from app.services.home_agent.task_registry import TASKS
from app.services.home_agent.executor import fetch_home_context
from app.services.home_agent.weather import fetch_weather
from app.services.home_upcoming_service import get_home_upcoming

router = APIRouter(prefix="/api/home", tags=["home"])


@router.get("/tasks", response_model=HomeTaskListResponse)
async def list_home_tasks(
    tenant: TenantContext = Depends(get_tenant_context),
):
    tasks = [
        HomeTaskInfo(
            id=t.id,
            title=t.title,
            description=t.description,
            icon=t.icon,
            category=t.category,  # type: ignore
            estimated_minutes=t.estimated_minutes,
        )
        for t in TASKS.values()
    ]
    return HomeTaskListResponse(
        tasks=tasks,
        openai_configured=bool(settings.openai_api_key),
        openai_model=settings.openai_model,
        openai_model_fallback=settings.openai_model_fallback,
    )


@router.get("/context", response_model=HomeContextResponse)
async def home_context(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    data = await fetch_home_context(db, tenant.tenant_id)
    return HomeContextResponse(**data)


@router.get("/upcoming", response_model=HomeUpcomingResponse)
async def home_upcoming(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    items = await get_home_upcoming(db, tenant.tenant_id)
    return HomeUpcomingResponse(items=items)


@router.get("/weather", response_model=HomeWeatherResponse)
async def home_weather(city: str = Query("Frankfurt am Main", min_length=2, max_length=120)):
    data = await fetch_weather(city)
    return HomeWeatherResponse(**data)


@router.post("/agent/start", response_model=AgentSessionResponse)
async def agent_start(
    data: AgentStartRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    if data.task_id not in TASKS:
        raise HTTPException(404, "Task nicht gefunden")
    session = create_session(tenant.tenant_id, data.task_id)
    return await build_session_response(db, session)


@router.post("/agent/{session_id}/advance", response_model=AgentSessionResponse)
async def agent_advance(
    session_id: str,
    data: AgentAdvanceRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    session = get_session(session_id, tenant.tenant_id)
    if not session:
        raise HTTPException(404, "Session nicht gefunden")
    try:
        return await advance_session(
            db,
            session,
            field=data.field,
            value=data.value,
            values=data.values,
            confirmed=data.confirmed,
            choice=data.choice,
        )
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/agent/{session_id}/cancel", response_model=AgentSessionResponse)
async def agent_cancel(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    session = get_session(session_id, tenant.tenant_id)
    if not session:
        raise HTTPException(404, "Session nicht gefunden")
    cancel_session(session_id, tenant.tenant_id)
    session.status = "cancelled"
    from app.schemas.home_agent import AgentStepUI

    return AgentSessionResponse(
        session_id=session.id,
        task_id=session.task_id,
        task_title=TASKS[session.task_id].title,
        status="cancelled",
        step_index=session.step_index,
        step_total=1,
        ui=AgentStepUI(type="result", prompt="Joystick zurückgesetzt."),
        slots=dict(session.slots),
    )


@router.post("/agent/polish", response_model=AgentPolishResponse)
async def agent_polish(data: AgentPolishRequest):
    text, used, model_used = await polish_with_openai(
        data.text,
        kind=data.kind,
        context=data.context,
    )
    return AgentPolishResponse(text=text, used_openai=used, model_used=model_used)
