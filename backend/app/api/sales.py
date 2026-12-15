import uuid
from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.tenant import TenantContext, get_tenant_context, require_lead
from app.models.lead import Lead, LeadStatus
from app.models.sales import (
    AppointmentStatus,
    SalesAppointment,
    SalesTask,
    TaskPriority,
    TaskStatus,
)
from app.models.sales_activity import ActivityType, SalesActivity
from app.schemas.sales import (
    SalesAppointmentCreate,
    SalesAppointmentResponse,
    SalesAppointmentUpdate,
    SalesStatsResponse,
    SalesTaskCreate,
    SalesTaskResponse,
    SalesTaskUpdate,
)
from app.schemas.sales_activity import (
    CallLogCreate,
    SalesActivityCreate,
    SalesActivityResponse,
)
from app.models.sales_comment import SalesLeadComment
from app.models.sales_notification import SalesNotification
from app.models.tenant import TenantMember
from app.schemas.campaign_reply import CampaignReplyResponse
from app.schemas.sales_hub import (
    AiPolishRequest,
    AiPolishResponse,
    LeadCommentCreate,
    LeadCommentResponse,
    LeadOutreachSummary,
    NotificationResolveRequest,
    DismissItemRequest,
    ResolveItemRequest,
    SalesNotificationResponse,
    SalesUserProfile,
    TeamMemberResponse,
)
from app.services.notification_resolve_service import resolve_notification as do_resolve_notification
from app.services.resolve_item_service import dismiss_sales_item, resolve_sales_item
from app.services.activity_service import log_activity
from app.services.comment_ai_service import polish_sales_comment
from app.services.lead_outreach_service import get_lead_outreach_summary
from app.services.notification_service import notify_team
from app.models.sales_notification import NotificationKind

router = APIRouter(prefix="/api/sales", tags=["sales"])


def _task_to_response(task: SalesTask, lead_name: Optional[str] = None) -> SalesTaskResponse:
    return SalesTaskResponse(
        id=task.id,
        lead_id=task.lead_id,
        parent_id=task.parent_id,
        title=task.title,
        description=task.description,
        due_at=task.due_at,
        priority=task.priority.value,
        status=task.status.value,
        created_at=task.created_at,
        updated_at=task.updated_at,
        subtasks=[_task_to_response(st) for st in (task.subtasks or [])],
        lead_company_name=lead_name,
    )


async def _get_lead_name(
    db: AsyncSession, lead_id: int, tenant_id
) -> Optional[str]:
    result = await db.execute(
        select(Lead.company_name).where(Lead.id == lead_id, Lead.tenant_id == tenant_id)
    )
    return result.scalar_one_or_none()


async def _require_task(db: AsyncSession, task_id: int, tenant_id):
    task = await db.get(SalesTask, task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    await require_lead(db, task.lead_id, tenant_id)
    return task


async def _require_appointment(db: AsyncSession, appointment_id: int, tenant_id):
    appt = await db.get(SalesAppointment, appointment_id)
    if not appt:
        raise HTTPException(404, "Appointment not found")
    await require_lead(db, appt.lead_id, tenant_id)
    return appt


@router.get("/stats", response_model=SalesStatsResponse)
async def sales_stats(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    now = datetime.utcnow()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = today_start + timedelta(days=1)
    tid = tenant.tenant_id

    open_tasks = await db.scalar(
        select(func.count())
        .select_from(SalesTask)
        .join(Lead, SalesTask.lead_id == Lead.id)
        .where(
            Lead.tenant_id == tid,
            SalesTask.parent_id.is_(None),
            SalesTask.status.in_([TaskStatus.TODO, TaskStatus.IN_PROGRESS]),
        )
    )
    overdue_tasks = await db.scalar(
        select(func.count())
        .select_from(SalesTask)
        .join(Lead, SalesTask.lead_id == Lead.id)
        .where(
            Lead.tenant_id == tid,
            SalesTask.parent_id.is_(None),
            SalesTask.status.in_([TaskStatus.TODO, TaskStatus.IN_PROGRESS]),
            SalesTask.due_at.isnot(None),
            SalesTask.due_at < now,
        )
    )
    today_appointments = await db.scalar(
        select(func.count())
        .select_from(SalesAppointment)
        .join(Lead, SalesAppointment.lead_id == Lead.id)
        .where(
            Lead.tenant_id == tid,
            SalesAppointment.status == AppointmentStatus.SCHEDULED,
            SalesAppointment.starts_at >= today_start,
            SalesAppointment.starts_at < today_end,
        )
    )
    waiting = await db.scalar(
        select(func.count()).select_from(Lead).where(
            Lead.tenant_id == tid, Lead.status == LeadStatus.WAITING
        )
    )
    qualified = await db.scalar(
        select(func.count()).select_from(Lead).where(
            Lead.tenant_id == tid, Lead.status == LeadStatus.QUALIFIED
        )
    )
    contacted = await db.scalar(
        select(func.count()).select_from(Lead).where(
            Lead.tenant_id == tid, Lead.status == LeadStatus.CONTACTED
        )
    )
    converted = await db.scalar(
        select(func.count()).select_from(Lead).where(
            Lead.tenant_id == tid, Lead.status == LeadStatus.CONVERTED
        )
    )

    return SalesStatsResponse(
        open_tasks=open_tasks or 0,
        overdue_tasks=overdue_tasks or 0,
        today_appointments=today_appointments or 0,
        pipeline_waiting=waiting or 0,
        pipeline_qualified=qualified or 0,
        pipeline_contacted=contacted or 0,
        pipeline_converted=converted or 0,
    )


@router.get("/tasks", response_model=List[SalesTaskResponse])
async def list_tasks(
    lead_id: Optional[int] = None,
    status: Optional[str] = None,
    include_subtasks: bool = True,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    q = (
        select(SalesTask)
        .join(Lead, SalesTask.lead_id == Lead.id)
        .where(Lead.tenant_id == tenant.tenant_id, SalesTask.parent_id.is_(None))
    )
    if lead_id is not None:
        q = q.where(SalesTask.lead_id == lead_id)
    if status:
        try:
            q = q.where(SalesTask.status == TaskStatus(status))
        except ValueError:
            raise HTTPException(400, f"Invalid status: {status}")
    if include_subtasks:
        q = q.options(selectinload(SalesTask.subtasks))
    q = q.order_by(SalesTask.due_at.asc().nullslast(), SalesTask.created_at.desc())

    result = await db.execute(q)
    tasks = result.scalars().all()

    lead_ids = {t.lead_id for t in tasks}
    names: dict[int, str] = {}
    if lead_ids:
        lr = await db.execute(
            select(Lead.id, Lead.company_name).where(
                Lead.id.in_(lead_ids), Lead.tenant_id == tenant.tenant_id
            )
        )
        names = {row[0]: row[1] for row in lr.all()}

    return [_task_to_response(t, names.get(t.lead_id)) for t in tasks]


@router.post("/tasks", response_model=SalesTaskResponse, status_code=201)
async def create_task(
    data: SalesTaskCreate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    lead = await require_lead(db, data.lead_id, tenant.tenant_id)

    if data.parent_id:
        parent = await db.get(SalesTask, data.parent_id)
        if not parent or parent.lead_id != data.lead_id:
            raise HTTPException(400, "Invalid parent task")

    try:
        priority = TaskPriority(data.priority)
        status = TaskStatus(data.status)
    except ValueError as e:
        raise HTTPException(400, str(e))

    task = SalesTask(
        lead_id=data.lead_id,
        parent_id=data.parent_id,
        title=data.title,
        description=data.description,
        due_at=data.due_at,
        priority=priority,
        status=status,
    )
    db.add(task)
    await db.flush()
    await log_activity(
        db,
        tenant.tenant_id,
        data.lead_id,
        ActivityType.TASK_CREATED,
        f"Aufgabe: {data.title}",
        payload={"task_id": task.id},
    )
    await notify_team(
        db,
        tenant.tenant_id,
        kind=NotificationKind.TASK_CREATED,
        title=f"Neue Aufgabe: {data.title}",
        body=lead.company_name,
        lead_id=data.lead_id,
        payload={"task_id": task.id},
    )
    await db.commit()
    await db.refresh(task, ["subtasks"])
    return _task_to_response(task, lead.company_name)


@router.patch("/tasks/{task_id}", response_model=SalesTaskResponse)
async def update_task(
    task_id: int,
    data: SalesTaskUpdate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    task = await _require_task(db, task_id, tenant.tenant_id)
    old_status = task.status.value

    if data.title is not None:
        task.title = data.title
    if data.description is not None:
        task.description = data.description
    if data.due_at is not None:
        task.due_at = data.due_at
    if data.priority is not None:
        try:
            task.priority = TaskPriority(data.priority)
        except ValueError:
            raise HTTPException(400, f"Invalid priority: {data.priority}")
    if data.status is not None:
        try:
            task.status = TaskStatus(data.status)
        except ValueError:
            raise HTTPException(400, f"Invalid status: {data.status}")

    if data.status is not None and task.status.value == "done" and old_status != "done":
        await log_activity(
            db,
            tenant.tenant_id,
            task.lead_id,
            ActivityType.TASK_COMPLETED,
            f"Erledigt: {task.title}",
            payload={"task_id": task.id},
        )

    await db.commit()
    await db.refresh(task, ["subtasks"])
    lead_name = await _get_lead_name(db, task.lead_id, tenant.tenant_id)
    return _task_to_response(task, lead_name)


@router.delete("/tasks/{task_id}", status_code=204)
async def delete_task(
    task_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    task = await _require_task(db, task_id, tenant.tenant_id)
    await db.delete(task)
    await db.commit()


@router.get("/appointments", response_model=List[SalesAppointmentResponse])
async def list_appointments(
    lead_id: Optional[int] = None,
    from_date: Optional[datetime] = Query(None, alias="from"),
    to_date: Optional[datetime] = Query(None, alias="to"),
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    q = select(SalesAppointment).join(Lead, SalesAppointment.lead_id == Lead.id).where(
        Lead.tenant_id == tenant.tenant_id
    )
    if lead_id is not None:
        q = q.where(SalesAppointment.lead_id == lead_id)
    if from_date:
        q = q.where(SalesAppointment.starts_at >= from_date)
    if to_date:
        q = q.where(SalesAppointment.starts_at <= to_date)
    q = q.order_by(SalesAppointment.starts_at.asc())

    result = await db.execute(q)
    appointments = result.scalars().all()

    lead_ids = {a.lead_id for a in appointments}
    names: dict[int, str] = {}
    if lead_ids:
        lr = await db.execute(
            select(Lead.id, Lead.company_name).where(
                Lead.id.in_(lead_ids), Lead.tenant_id == tenant.tenant_id
            )
        )
        names = {row[0]: row[1] for row in lr.all()}

    return [
        SalesAppointmentResponse(
            id=a.id,
            lead_id=a.lead_id,
            title=a.title,
            starts_at=a.starts_at,
            ends_at=a.ends_at,
            location=a.location,
            notes=a.notes,
            status=a.status.value,
            created_at=a.created_at,
            updated_at=a.updated_at,
            lead_company_name=names.get(a.lead_id),
        )
        for a in appointments
    ]


@router.post("/appointments", response_model=SalesAppointmentResponse, status_code=201)
async def create_appointment(
    data: SalesAppointmentCreate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    lead = await require_lead(db, data.lead_id, tenant.tenant_id)

    try:
        status = AppointmentStatus(data.status)
    except ValueError:
        raise HTTPException(400, f"Invalid status: {data.status}")

    appt = SalesAppointment(
        lead_id=data.lead_id,
        title=data.title,
        starts_at=data.starts_at,
        ends_at=data.ends_at,
        location=data.location,
        notes=data.notes,
        status=status,
    )
    db.add(appt)
    await db.flush()
    await log_activity(
        db,
        tenant.tenant_id,
        data.lead_id,
        ActivityType.APPOINTMENT,
        f"Termin: {data.title}",
        body=data.notes,
        payload={"appointment_id": appt.id, "starts_at": data.starts_at.isoformat()},
        occurred_at=data.starts_at,
    )
    when = data.starts_at.strftime("%d.%m.%Y %H:%M")
    await notify_team(
        db,
        tenant.tenant_id,
        kind=NotificationKind.APPOINTMENT,
        title=f"Termin: {data.title}",
        body=f"{lead.company_name} · {when}",
        lead_id=data.lead_id,
        payload={
            "appointment_id": appt.id,
            "starts_at": data.starts_at.isoformat(),
            "task_id": None,
        },
    )
    await db.commit()
    await db.refresh(appt)
    return SalesAppointmentResponse(
        id=appt.id,
        lead_id=appt.lead_id,
        title=appt.title,
        starts_at=appt.starts_at,
        ends_at=appt.ends_at,
        location=appt.location,
        notes=appt.notes,
        status=appt.status.value,
        created_at=appt.created_at,
        updated_at=appt.updated_at,
        lead_company_name=lead.company_name,
    )


@router.get("/activities", response_model=List[SalesActivityResponse])
async def list_activities(
    lead_id: Optional[int] = None,
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    q = select(SalesActivity).where(SalesActivity.tenant_id == tenant.tenant_id)
    if lead_id is not None:
        await require_lead(db, lead_id, tenant.tenant_id)
        q = q.where(SalesActivity.lead_id == lead_id)
    q = q.order_by(SalesActivity.occurred_at.desc()).limit(limit)
    result = await db.execute(q)
    rows = result.scalars().all()
    names: dict[int, str] = {}
    if rows:
        ids = {r.lead_id for r in rows}
        lr = await db.execute(
            select(Lead.id, Lead.company_name).where(
                Lead.id.in_(ids), Lead.tenant_id == tenant.tenant_id
            )
        )
        names = {row[0]: row[1] for row in lr.all()}
    return [
        SalesActivityResponse(
            id=a.id,
            lead_id=a.lead_id,
            activity_type=a.activity_type.value,
            title=a.title,
            body=a.body,
            payload=a.payload or {},
            occurred_at=a.occurred_at,
            created_at=a.created_at,
            lead_company_name=names.get(a.lead_id),
        )
        for a in rows
    ]


@router.post("/activities", response_model=SalesActivityResponse, status_code=201)
async def create_activity(
    data: SalesActivityCreate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    lead = await require_lead(db, data.lead_id, tenant.tenant_id)
    try:
        atype = ActivityType(data.activity_type)
    except ValueError:
        raise HTTPException(400, f"Invalid activity_type: {data.activity_type}")
    row = await log_activity(
        db,
        tenant.tenant_id,
        data.lead_id,
        atype,
        data.title,
        body=data.body,
        payload=data.payload,
        occurred_at=data.occurred_at,
    )
    await db.commit()
    await db.refresh(row)
    return SalesActivityResponse(
        id=row.id,
        lead_id=row.lead_id,
        activity_type=row.activity_type.value,
        title=row.title,
        body=row.body,
        payload=row.payload or {},
        occurred_at=row.occurred_at,
        created_at=row.created_at,
        lead_company_name=lead.company_name,
    )


@router.post("/calls", response_model=SalesActivityResponse, status_code=201)
async def log_call(
    data: CallLogCreate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    lead = await require_lead(db, data.lead_id, tenant.tenant_id)
    labels = {
        "reached": "Anruf: erreicht",
        "voicemail": "Anruf: Mailbox",
        "no_answer": "Anruf: kein Ergebnis",
        "wrong_number": "Anruf: falsche Nummer",
        "callback": "Anruf: Rückruf vereinbart",
        "callback_done": "Anruf: Rückruf durchgeführt",
    }
    title = labels.get(data.outcome, f"Anruf: {data.outcome}")
    task_id = None
    follow_up_at = data.follow_up_at
    if data.outcome == "callback_done":
        follow_up_at = None
    elif data.outcome == "callback" or follow_up_at:
        from app.models.sales import SalesTask, TaskPriority, TaskStatus

        if not follow_up_at:
            follow_up_at = datetime.utcnow() + timedelta(days=1)
        task = SalesTask(
            lead_id=data.lead_id,
            title=f"Rückruf: {lead.company_name}",
            due_at=follow_up_at,
            priority=TaskPriority.HIGH,
            status=TaskStatus.TODO,
        )
        db.add(task)
        await db.flush()
        task_id = task.id
        await notify_team(
            db,
            tenant.tenant_id,
            kind=NotificationKind.TASK_CREATED,
            title=f"Rückruf: {lead.company_name}",
            body=follow_up_at.strftime("%d.%m.%Y %H:%M"),
            lead_id=data.lead_id,
            payload={"task_id": task_id},
        )

    row = await log_activity(
        db,
        tenant.tenant_id,
        data.lead_id,
        ActivityType.CALL,
        title,
        body=data.notes,
        payload={
            "outcome": data.outcome,
            "duration_seconds": data.duration_seconds,
            "follow_up_at": follow_up_at.isoformat() if follow_up_at else None,
            "task_id": task_id,
        },
    )

    if data.outcome == "callback_done":
        from app.services.activity_intelligence import mark_activity_resolved

        await mark_activity_resolved(row, "callback_done", data.notes, preserve_title=True)

    call_body = data.notes or lead.company_name
    if follow_up_at:
        call_body = f"{lead.company_name} · {follow_up_at.strftime('%d.%m.%Y %H:%M')}"
        if data.notes:
            call_body = f"{call_body} — {data.notes}"

    await notify_team(
        db,
        tenant.tenant_id,
        kind=NotificationKind.CALL,
        title=title,
        body=call_body,
        lead_id=data.lead_id,
        payload={
            "outcome": data.outcome,
            "activity_id": row.id,
            "task_id": task_id,
            "follow_up_at": follow_up_at.isoformat() if follow_up_at else None,
        },
    )
    await db.commit()
    await db.refresh(row)
    return SalesActivityResponse(
        id=row.id,
        lead_id=row.lead_id,
        activity_type=row.activity_type.value,
        title=row.title,
        body=row.body,
        payload=row.payload or {},
        occurred_at=row.occurred_at,
        created_at=row.created_at,
        lead_company_name=lead.company_name,
    )


@router.patch("/appointments/{appointment_id}", response_model=SalesAppointmentResponse)
async def update_appointment(
    appointment_id: int,
    data: SalesAppointmentUpdate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    appt = await _require_appointment(db, appointment_id, tenant.tenant_id)

    if data.title is not None:
        appt.title = data.title
    if data.starts_at is not None:
        appt.starts_at = data.starts_at
    if data.ends_at is not None:
        appt.ends_at = data.ends_at
    if data.location is not None:
        appt.location = data.location
    if data.notes is not None:
        appt.notes = data.notes
    if data.status is not None:
        try:
            appt.status = AppointmentStatus(data.status)
        except ValueError:
            raise HTTPException(400, f"Invalid status: {data.status}")

    await db.commit()
    await db.refresh(appt)
    lead_name = await _get_lead_name(db, appt.lead_id, tenant.tenant_id)
    return SalesAppointmentResponse(
        id=appt.id,
        lead_id=appt.lead_id,
        title=appt.title,
        starts_at=appt.starts_at,
        ends_at=appt.ends_at,
        location=appt.location,
        notes=appt.notes,
        status=appt.status.value,
        created_at=appt.created_at,
        updated_at=appt.updated_at,
        lead_company_name=lead_name,
    )


@router.delete("/appointments/{appointment_id}", status_code=204)
async def delete_appointment(
    appointment_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    appt = await _require_appointment(db, appointment_id, tenant.tenant_id)
    await db.delete(appt)
    await db.commit()


@router.get("/pipeline")
async def pipeline_leads(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Leads grouped by sales-relevant status for kanban."""
    from app.services.campaign_reply_service import latest_reply_previews

    stages = ["waiting", "qualified", "contacted", "converted"]
    result = await db.execute(
        select(Lead)
        .where(
            Lead.tenant_id == tenant.tenant_id,
            Lead.status.in_([LeadStatus(s) for s in stages]),
        )
        .order_by(Lead.lead_score.desc())
    )
    leads = result.scalars().all()
    previews = await latest_reply_previews(
        db, tenant.tenant_id, [lead.id for lead in leads]
    )
    grouped: dict[str, list] = {s: [] for s in stages}
    for lead in leads:
        extra = previews.get(lead.id, {})
        grouped[lead.status.value].append({
            "id": lead.id,
            "company_name": lead.company_name,
            "contact_name": lead.contact_name,
            "contact_role": lead.contact_role,
            "email": lead.email,
            "contact_email": lead.contact_email,
            "phone": lead.phone,
            "website": lead.website,
            "geschaeftsfuehrer": lead.geschaeftsfuehrer,
            "city": lead.city,
            "postal_code": lead.postal_code,
            "bundesland": lead.bundesland,
            "lead_score": lead.lead_score,
            "status": lead.status.value,
            "industry": lead.industry,
            **extra,
        })
    return grouped


def _display_name_for_user(user_id: uuid.UUID, index: int = 0) -> str:
    short = str(user_id).replace("-", "")[:6].upper()
    return f"Team {short}" if short else f"Teammitglied {index + 1}"


@router.get("/me", response_model=SalesUserProfile)
async def sales_me(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    from app.services.workspace_settings_service import get_or_create_settings

    uid = str(tenant.user_id) if tenant.user_id else "local"
    ws = await get_or_create_settings(db, tenant.tenant_id, tenant.name)
    name = ws.owner_display_name or tenant.name
    return SalesUserProfile(
        user_id=uid,
        display_name=name,
        avatar_url=ws.owner_avatar_url,
        role=tenant.role.value if tenant.role else None,
    )


@router.get("/team", response_model=List[TeamMemberResponse])
async def sales_team(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    result = await db.execute(
        select(TenantMember).where(TenantMember.tenant_id == tenant.tenant_id)
    )
    members = list(result.scalars().all())
    if not members:
        return [
            TeamMemberResponse(
                user_id=str(tenant.user_id or tenant.tenant_id),
                display_name=tenant.name,
                role="member",
            )
        ]
    return [
        TeamMemberResponse(
            user_id=str(m.user_id),
            display_name=(
                m.display_name
                or (m.email.split("@")[0] if m.email else None)
                or _display_name_for_user(m.user_id, i)
            ),
            role=m.role.value,
        )
        for i, m in enumerate(members)
    ]


@router.get("/notifications", response_model=List[SalesNotificationResponse])
async def list_notifications(
    unread_only: bool = False,
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    q = select(SalesNotification).where(SalesNotification.tenant_id == tenant.tenant_id)
    if tenant.user_id:
        q = q.where(
            (SalesNotification.user_id.is_(None))
            | (SalesNotification.user_id == tenant.user_id)
        )
    if unread_only:
        q = q.where(SalesNotification.read.is_(False))
    q = q.order_by(SalesNotification.created_at.desc()).limit(limit)
    rows = list((await db.execute(q)).scalars().all())
    lead_names: dict[int, str] = {}
    if rows:
        lids = {r.lead_id for r in rows if r.lead_id}
        if lids:
            lr = await db.execute(
                select(Lead.id, Lead.company_name).where(
                    Lead.id.in_(lids), Lead.tenant_id == tenant.tenant_id
                )
            )
            lead_names = {row[0]: row[1] for row in lr.all()}
    return [
        SalesNotificationResponse(
            id=n.id,
            kind=n.kind.value,
            title=n.title,
            body=n.body,
            lead_id=n.lead_id,
            lead_company_name=lead_names.get(n.lead_id) if n.lead_id else None,
            payload=n.payload or {},
            read=n.read,
            resolved=n.resolved,
            created_at=n.created_at,
        )
        for n in rows
    ]


@router.post("/notifications/{notification_id}/resolve", response_model=SalesNotificationResponse)
async def resolve_notification_endpoint(
    notification_id: int,
    data: NotificationResolveRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    n = await db.get(SalesNotification, notification_id)
    if not n or n.tenant_id != tenant.tenant_id:
        raise HTTPException(404, "Notification not found")
    author = data.author_name or (tenant.name if tenant.user_id else f"{tenant.name} Sales")
    await do_resolve_notification(
        db,
        n,
        tenant.tenant_id,
        feedback=data.feedback,
        comment=data.comment,
        author_name=author,
    )
    await db.commit()
    await db.refresh(n)
    lead_name = None
    if n.lead_id:
        lead_name = await _get_lead_name(db, n.lead_id, tenant.tenant_id)
    return SalesNotificationResponse(
        id=n.id,
        kind=n.kind.value,
        title=n.title,
        body=n.body,
        lead_id=n.lead_id,
        lead_company_name=lead_name,
        payload=n.payload or {},
        read=n.read,
        resolved=n.resolved,
        created_at=n.created_at,
    )


@router.post("/items/resolve")
async def resolve_item_endpoint(
    data: ResolveItemRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    await require_lead(db, data.lead_id, tenant.tenant_id)
    author = data.author_name or (tenant.name if tenant.user_id else f"{tenant.name} Sales")
    try:
        result = await resolve_sales_item(
            db,
            tenant.tenant_id,
            data.lead_id,
            data.item_type,
            data.item_id,
            feedback=data.feedback,
            comment=data.comment,
            author_name=author,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    await db.commit()
    return result


@router.post("/items/dismiss")
async def dismiss_item_endpoint(
    data: DismissItemRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    await require_lead(db, data.lead_id, tenant.tenant_id)
    try:
        result = await dismiss_sales_item(
            db,
            tenant.tenant_id,
            data.lead_id,
            data.item_type,
            data.item_id,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    await db.commit()
    return result


@router.patch("/notifications/{notification_id}/read")
async def mark_notification_read(
    notification_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    n = await db.get(SalesNotification, notification_id)
    if not n or n.tenant_id != tenant.tenant_id:
        raise HTTPException(404, "Notification not found")
    n.read = True
    await db.commit()
    return {"ok": True}


@router.post("/notifications/read-all")
async def mark_all_notifications_read(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    result = await db.execute(
        select(SalesNotification).where(
            SalesNotification.tenant_id == tenant.tenant_id,
            SalesNotification.read.is_(False),
        )
    )
    for n in result.scalars().all():
        n.read = True
    await db.commit()
    return {"ok": True}


@router.get("/leads/{lead_id}/comments", response_model=List[LeadCommentResponse])
async def list_lead_comments(
    lead_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    await require_lead(db, lead_id, tenant.tenant_id)
    result = await db.execute(
        select(SalesLeadComment)
        .where(
            SalesLeadComment.lead_id == lead_id,
            SalesLeadComment.tenant_id == tenant.tenant_id,
        )
        .order_by(SalesLeadComment.created_at.asc())
    )
    return [
        LeadCommentResponse(
            id=c.id,
            lead_id=c.lead_id,
            author_user_id=str(c.author_user_id) if c.author_user_id else None,
            author_name=c.author_name,
            author_avatar_url=c.author_avatar_url,
            body=c.body,
            mentions=[str(m) for m in (c.mentions or [])],
            created_at=c.created_at,
        )
        for c in result.scalars().all()
    ]


@router.post("/leads/{lead_id}/comments", response_model=LeadCommentResponse, status_code=201)
async def create_lead_comment(
    lead_id: int,
    data: LeadCommentCreate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    lead = await require_lead(db, lead_id, tenant.tenant_id)
    author_name = data.author_name or (tenant.name if tenant.user_id else f"{tenant.name} Sales")
    mention_uuids: list[uuid.UUID] = []
    for mid in data.mention_user_ids:
        try:
            mention_uuids.append(uuid.UUID(str(mid)))
        except ValueError:
            continue

    row = SalesLeadComment(
        tenant_id=tenant.tenant_id,
        lead_id=lead_id,
        author_user_id=tenant.user_id,
        author_name=author_name,
        author_avatar_url=data.author_avatar_url,
        body=data.body.strip(),
        mentions=[str(m) for m in mention_uuids],
    )
    db.add(row)
    await db.flush()
    await log_activity(
        db,
        tenant.tenant_id,
        lead_id,
        ActivityType.NOTE,
        f"Kommentar von {author_name}",
        body=data.body[:500],
        payload={"comment_id": row.id},
    )
    if mention_uuids:
        await notify_team(
            db,
            tenant.tenant_id,
            kind=NotificationKind.COMMENT_MENTION,
            title=f"{author_name} hat dich erwähnt",
            body=f"{lead.company_name}: {data.body[:120]}",
            lead_id=lead_id,
            payload={"comment_id": row.id},
            user_ids=mention_uuids,
        )
    await db.commit()
    await db.refresh(row)
    return LeadCommentResponse(
        id=row.id,
        lead_id=row.lead_id,
        author_user_id=str(row.author_user_id) if row.author_user_id else None,
        author_name=row.author_name,
        author_avatar_url=row.author_avatar_url,
        body=row.body,
        mentions=row.mentions or [],
        created_at=row.created_at,
    )


@router.post("/comments/ai-polish", response_model=AiPolishResponse)
async def ai_polish_comment(data: AiPolishRequest):
    return AiPolishResponse(text=polish_sales_comment(data.text, context=data.context))


@router.get("/leads/{lead_id}/outreach", response_model=LeadOutreachSummary)
async def lead_outreach(
    lead_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    await require_lead(db, lead_id, tenant.tenant_id)
    return await get_lead_outreach_summary(db, lead_id, tenant.tenant_id)


@router.get("/leads/{lead_id}/campaign-replies", response_model=List[CampaignReplyResponse])
async def lead_campaign_replies(
    lead_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    from app.services.campaign_reply_service import list_lead_replies

    await require_lead(db, lead_id, tenant.tenant_id)
    rows = await list_lead_replies(db, lead_id, tenant.tenant_id)
    return [CampaignReplyResponse(**r) for r in rows]
