"""Task-Ausführung — echte API-/DB-Aktionen."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.email_campaign import (
    CampaignStatus,
    EmailCampaign,
    EmailCampaignStep,
)
from app.models.job import JobStatus, JobType, ScrapeJob
from app.models.lead import Lead, LeadStatus
from app.schemas.email_campaign import CampaignStepCreate
from app.schemas.lead import GooglePlacesRequest
from app.services.campaign_activation_service import (
    activate_campaign_full,
    schedule_campaign,
)
from app.services.campaign_content_builder import (
    build_step_body_html,
    parse_step_count,
)
from app.services.home_agent.task_registry import AgentTaskDef
from app.services.job_runner import create_and_run_job
from app.services.schedule_parse import format_scheduled_de, parse_scheduled_at
from app.services.lead_group_service import create_group, add_all_from_saved_filter
from app.services.lead_service import get_stats_summary


async def execute_task(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    task: AgentTaskDef,
    slots: Dict[str, Any],
) -> Dict[str, Any]:
    tid = task.id
    if tid == "pulse_insights":
        return await _exec_pulse(db, tenant_id)
    if tid == "sales_snapshot":
        return await _exec_sales(db, tenant_id)
    if tid == "discovery_google":
        return await _exec_discovery(db, tenant_id, slots)
    if tid == "lead_group_city":
        return await _exec_lead_group(db, tenant_id, slots)
    if tid == "campaign_setup":
        return await _exec_campaign(db, tenant_id, slots)
    return {"message": "Unbekannte Aufgabe."}


async def _exec_pulse(db: AsyncSession, tenant_id: uuid.UUID) -> Dict[str, Any]:
    result = await db.execute(
        select(ScrapeJob)
        .where(ScrapeJob.tenant_id == tenant_id)
        .order_by(ScrapeJob.created_at.desc())
        .limit(12)
    )
    jobs = list(result.scalars().all())
    running = [j for j in jobs if j.status == JobStatus.RUNNING]
    completed = [j for j in jobs if j.status == JobStatus.COMPLETED]
    failed = [j for j in jobs if j.status == JobStatus.FAILED]

    lines = [
        f"**Pulse:** {len(running)} laufend, {len(completed)} kürzlich fertig, {len(failed)} fehlgeschlagen.",
    ]
    if running:
        lines.append("Laufend: " + ", ".join(f"#{j.id} ({j.job_type.value})" for j in running[:5]))
    if failed:
        j = failed[0]
        lines.append(f"Letzter Fehler: Job #{j.id} — {(j.error_message or 'ohne Detail')[:120]}")

    return {
        "message": "\n".join(lines),
        "running": len(running),
        "failed": len(failed),
        "navigate_to": "jobs",
    }


async def _exec_sales(db: AsyncSession, tenant_id: uuid.UUID) -> Dict[str, Any]:
    stats = await get_stats_summary(db, tenant_id)
    waiting = (
        await db.execute(
            select(func.count(Lead.id)).where(
                Lead.tenant_id == tenant_id,
                Lead.status == LeadStatus.WAITING,
            )
        )
    ).scalar() or 0

    open_tasks = 0
    try:
        from app.models.sales import SalesTask, TaskStatus

        open_tasks = (
            await db.execute(
                select(func.count(SalesTask.id))
                .select_from(SalesTask)
                .join(Lead, SalesTask.lead_id == Lead.id)
                .where(
                    Lead.tenant_id == tenant_id,
                    SalesTask.parent_id.is_(None),
                    SalesTask.status.in_([TaskStatus.TODO, TaskStatus.IN_PROGRESS]),
                )
            )
        ).scalar() or 0
    except Exception:
        pass

    msg = (
        f"**Sales:** {waiting} in Gewartet · {stats.get('qualified', 0)} qualifiziert · "
        f"{open_tasks} offene Aufgaben."
    )
    if waiting:
        msg += " Antworten warten auf Bearbeitung im Sales Hub."

    return {
        "message": msg,
        "pipeline_waiting": int(waiting),
        "navigate_to": "sales",
    }


async def _exec_discovery(
    db: AsyncSession, tenant_id: uuid.UUID, slots: Dict[str, Any]
) -> Dict[str, Any]:
    query = str(slots.get("query") or "").strip()
    location = str(slots.get("location") or "Deutschland").strip()
    max_results = int(slots.get("max_results") or 200)
    start_mode = str(slots.get("start_mode") or "")

    data = GooglePlacesRequest(
        query=query,
        location=location,
        max_results=max_results,
        deep_search=max_results >= 200,
        with_email=True,
    )
    when: Optional[datetime] = None
    if "Geplant" in start_mode:
        when = parse_scheduled_at(str(slots.get("scheduled_at") or ""))
        if not when:
            return {
                "message": "Discover nicht geplant — Datum/Uhrzeit im Kalender fehlt oder ungültig.",
                "navigate_to": "jobs",
            }
        if when <= datetime.utcnow():
            return {
                "message": "Startzeitpunkt muss in der Zukunft liegen.",
                "navigate_to": "jobs",
            }

    job = await create_and_run_job(
        db,
        JobType.GOOGLE_PLACES,
        data.model_dump(),
        tenant_id,
        scheduled_start_at=when,
    )
    if when:
        return {
            "message": (
                f"Discover-Job **#{job.id}** geplant ab **{format_scheduled_de(when)}**: "
                f"„{query}“ in {location} (max. {max_results}). Pulse/Jobs zeigen den Start."
            ),
            "job_id": job.id,
            "navigate_to": "jobs",
        }
    return {
        "message": (
            f"Discover-Job **#{job.id}** gestartet: „{query}“ in {location} "
            f"(max. {max_results} Treffer). Fortschritt unter Pulse."
        ),
        "job_id": job.id,
        "navigate_to": "jobs",
    }


async def _exec_lead_group(
    db: AsyncSession, tenant_id: uuid.UUID, slots: Dict[str, Any]
) -> Dict[str, Any]:
    city = str(slots.get("city") or "").strip()
    name = str(slots.get("group_name") or f"Ordner · {city}").strip()
    saved_filter = {
        "city": [city],
        "has_email": True,
        "page": 1,
        "page_size": 50,
    }
    group = await create_group(
        db,
        tenant_id,
        name=name,
        saved_filter=saved_filter,
    )
    added = await add_all_from_saved_filter(db, group, tenant_id, limit=10_000)
    return {
        "message": (
            f"Ordner **„{name}“** (ID {group.id}) angelegt. "
            f"{added} Lead(s) per Filter „{city}“ synchronisiert."
        ),
        "group_id": group.id,
        "added": added,
        "navigate_to": "leads",
    }


async def _exec_campaign(
    db: AsyncSession, tenant_id: uuid.UUID, slots: Dict[str, Any]
) -> Dict[str, Any]:
    name = str(slots.get("campaign_name") or "Neue Kampagne").strip()
    subject = str(slots.get("subject") or "Kurze Nachfrage").strip()
    body_text = str(slots.get("body_text") or "").strip()
    audience = str(slots.get("audience") or "")
    filter_city = str(slots.get("filter_city") or "").strip()
    start_mode = str(slots.get("start_mode") or "")
    scheduled_raw = str(slots.get("scheduled_at") or "")
    snippet_pack = str(slots.get("snippet_pack") or "Keine Snippets")
    logo_url = str(slots.get("logo_url") or "").strip()
    n_steps = parse_step_count(str(slots.get("step_count") or ""))

    lead_filter: Dict[str, Any] = {
        "has_email": True,
        "audience_mode": "filter",
    }
    if "Stadt" in audience and filter_city:
        lead_filter["city"] = [filter_city]
    elif "manuell" in audience.lower():
        lead_filter["audience_mode"] = "filter"

    body_html_1 = build_step_body_html(
        body_text=body_text,
        snippet_pack=snippet_pack,
        logo_html=logo_url,
    )
    step_defs: list[CampaignStepCreate] = [
        CampaignStepCreate(
            step_order=1,
            delay_days=0,
            subject=subject,
            body_html=body_html_1,
            body_text=body_text or None,
        ),
    ]
    if n_steps >= 2:
        s2 = str(slots.get("subject_step2") or "Kurzes Follow-up").strip()
        b2 = str(slots.get("body_step2") or "").strip()
        step_defs.append(
            CampaignStepCreate(
                step_order=2,
                delay_days=3,
                subject=s2,
                body_html=build_step_body_html(body_text=b2),
                body_text=b2 or None,
            )
        )
    if n_steps >= 3:
        s3 = str(slots.get("subject_step3") or "Letzte Nachfrage").strip()
        b3 = str(slots.get("body_step3") or "").strip()
        step_defs.append(
            CampaignStepCreate(
                step_order=3,
                delay_days=3,
                subject=s3,
                body_html=build_step_body_html(body_text=b3),
                body_text=b3 or None,
            )
        )

    campaign = EmailCampaign(
        tenant_id=tenant_id,
        name=name,
        lead_filter=lead_filter,
        timezone="Europe/Berlin",
        max_per_day=100,
        sender_ids=[],
        planned_via="home_agent",
        status=CampaignStatus.DRAFT,
    )
    db.add(campaign)
    await db.flush()
    for step in step_defs:
        db.add(
            EmailCampaignStep(
                campaign_id=campaign.id,
                step_order=step.step_order,
                delay_days=step.delay_days,
                subject=step.subject,
                body_html=step.body_html,
                body_text=step.body_text,
            )
        )
    await db.commit()
    await db.refresh(campaign)

    enrolled = 0
    extra = ""
    if "Geplant" in start_mode:
        when = parse_scheduled_at(scheduled_raw)
        if not when:
            return {
                "message": (
                    f"Kampagne **„{name}“** (ID {campaign.id}) als Entwurf — "
                    "Kalender-Datum/Uhrzeit fehlt oder ungültig."
                ),
                "campaign_id": campaign.id,
                "navigate_to": "campaigns",
            }
        res = await schedule_campaign(
            db,
            campaign.id,
            tenant_id,
            scheduled_start_at=when,
            auto_activate=True,
            enroll_now=True,
        )
        enrolled = int(res.get("enrolled_preview") or 0)
        extra = res.get("message") or f"Geplant ab {format_scheduled_de(when)}"
    elif "Sofort" in start_mode:
        try:
            res = await activate_campaign_full(db, campaign.id, tenant_id)
            enroll = res.get("enroll") or {}
            enrolled = int(enroll.get("enrolled") or 0)
            extra = res.get("message") or ""
        except ValueError as e:
            extra = str(e)

    return {
        "message": (
            f"Kampagne **„{name}“** (ID {campaign.id}). "
            + (f"{enrolled} Lead(s). " if enrolled else "")
            + (extra or "In Outreach öffnen zum Feintuning.")
        ),
        "campaign_id": campaign.id,
        "enrolled": enrolled,
        "navigate_to": "campaigns",
    }


async def fetch_home_context(db: AsyncSession, tenant_id: uuid.UUID) -> Dict[str, Any]:
    stats = await get_stats_summary(db, tenant_id)
    waiting = (
        await db.execute(
            select(func.count(Lead.id)).where(
                Lead.tenant_id == tenant_id,
                Lead.status == LeadStatus.WAITING,
            )
        )
    ).scalar() or 0
    running_jobs = (
        await db.execute(
            select(func.count(ScrapeJob.id)).where(
                ScrapeJob.tenant_id == tenant_id,
                ScrapeJob.status == JobStatus.RUNNING,
            )
        )
    ).scalar() or 0
    active_campaigns = (
        await db.execute(
            select(func.count(EmailCampaign.id)).where(
                EmailCampaign.tenant_id == tenant_id,
                EmailCampaign.status == CampaignStatus.ACTIVE,
            )
        )
    ).scalar() or 0

    open_tasks = 0
    overdue_tasks = 0
    try:
        from datetime import datetime

        from app.models.sales import SalesTask, TaskStatus

        now = datetime.utcnow()
        open_tasks = (
            await db.execute(
                select(func.count(SalesTask.id))
                .select_from(SalesTask)
                .join(Lead, SalesTask.lead_id == Lead.id)
                .where(
                    Lead.tenant_id == tenant_id,
                    SalesTask.parent_id.is_(None),
                    SalesTask.status.in_([TaskStatus.TODO, TaskStatus.IN_PROGRESS]),
                )
            )
        ).scalar() or 0
        overdue_tasks = (
            await db.execute(
                select(func.count(SalesTask.id))
                .select_from(SalesTask)
                .join(Lead, SalesTask.lead_id == Lead.id)
                .where(
                    Lead.tenant_id == tenant_id,
                    SalesTask.parent_id.is_(None),
                    SalesTask.status.in_([TaskStatus.TODO, TaskStatus.IN_PROGRESS]),
                    SalesTask.due_at.isnot(None),
                    SalesTask.due_at < now,
                )
            )
        ).scalar() or 0
    except Exception:
        pass

    unmatched = 0
    try:
        from app.services.inbound_unmatched_service import count_unmatched

        unmatched = await count_unmatched(db, tenant_id)
    except Exception:
        pass

    return {
        "leads_total": stats["total_leads"],
        "leads_with_email": stats["with_email"],
        "open_tasks": int(open_tasks),
        "overdue_tasks": int(overdue_tasks),
        "pipeline_waiting": int(waiting),
        "running_jobs": int(running_jobs),
        "active_campaigns": int(active_campaigns),
        "unmatched_inbound": int(unmatched),
    }
