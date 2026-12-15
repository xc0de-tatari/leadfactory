"""E-Mail-Marketing-Status pro Lead (Runden, Sent, Open Score)."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.email_campaign import EmailCampaign, EmailCampaignStep
from app.models.email_queue import EmailCampaignEnrollment, EmailOutbox, OutboxStatus
from app.schemas.sales_hub import LeadOutreachCampaign, LeadOutreachRound, LeadOutreachSummary


async def get_lead_outreach_summary(
    db: AsyncSession, lead_id: int, tenant_id: uuid.UUID
) -> LeadOutreachSummary:
    enroll_result = await db.execute(
        select(EmailCampaignEnrollment)
        .where(
            EmailCampaignEnrollment.lead_id == lead_id,
            EmailCampaignEnrollment.tenant_id == tenant_id,
        )
        .order_by(EmailCampaignEnrollment.enrolled_at.desc())
    )
    enrollments = list(enroll_result.scalars().all())
    if not enrollments:
        return LeadOutreachSummary(lead_id=lead_id, campaigns=[])

    campaign_ids = {e.campaign_id for e in enrollments}
    campaigns_map: dict[int, EmailCampaign] = {}
    cr = await db.execute(
        select(EmailCampaign)
        .where(EmailCampaign.id.in_(campaign_ids), EmailCampaign.tenant_id == tenant_id)
        .options(selectinload(EmailCampaign.steps))
    )
    for c in cr.scalars().all():
        campaigns_map[c.id] = c

    outbox_result = await db.execute(
        select(EmailOutbox)
        .where(
            EmailOutbox.lead_id == lead_id,
            EmailOutbox.tenant_id == tenant_id,
            EmailOutbox.campaign_id.in_(campaign_ids),
        )
        .order_by(EmailOutbox.step_id.asc(), EmailOutbox.created_at.asc())
    )
    outbox_rows = list(outbox_result.scalars().all())

    step_ids = {o.step_id for o in outbox_rows}
    steps_map: dict[int, EmailCampaignStep] = {}
    if step_ids:
        sr = await db.execute(select(EmailCampaignStep).where(EmailCampaignStep.id.in_(step_ids)))
        for s in sr.scalars().all():
            steps_map[s.id] = s

    by_campaign_outbox: dict[int, list] = {}
    for o in outbox_rows:
        by_campaign_outbox.setdefault(o.campaign_id, []).append(o)

    campaigns_out: list[LeadOutreachCampaign] = []
    for enr in enrollments:
        camp = campaigns_map.get(enr.campaign_id)
        if not camp:
            continue
        step_orders = sorted({s.step_order for s in (camp.steps or [])})
        if not step_orders:
            step_orders = [1]

        rounds: list[LeadOutreachRound] = []
        out_for = by_campaign_outbox.get(enr.campaign_id, [])
        by_step: dict[int, list] = {}
        for o in out_for:
            step = steps_map.get(o.step_id)
            order = step.step_order if step else 1
            by_step.setdefault(order, []).append(o)

        for order in step_orders:
            rows = by_step.get(order, [])
            sent_row = next((r for r in rows if r.status == OutboxStatus.SENT), None)
            pending_row = next((r for r in rows if r.status == OutboxStatus.PENDING), None)
            failed_row = next((r for r in rows if r.status == OutboxStatus.FAILED), None)
            pick = sent_row or pending_row or failed_row or (rows[0] if rows else None)
            if sent_row:
                status = "sent"
            elif pending_row:
                status = "pending"
            elif failed_row:
                status = "failed"
            elif pick:
                status = pick.status.value
            else:
                status = "not_started"

            rounds.append(
                LeadOutreachRound(
                    step_order=order,
                    label=f"Runde {order}",
                    status=status,
                    subject=pick.subject if pick else None,
                    sent_at=sent_row.sent_at if sent_row else None,
                    scheduled_at=pick.scheduled_at if pick and not sent_row else None,
                )
            )

        campaigns_out.append(
            LeadOutreachCampaign(
                campaign_id=camp.id,
                campaign_name=camp.name,
                enrollment_id=enr.id,
                enrollment_status=enr.status.value,
                open_score=float(enr.open_score or 0),
                current_step_order=enr.current_step_order,
                rounds=rounds,
            )
        )

    return LeadOutreachSummary(lead_id=lead_id, campaigns=campaigns_out)
