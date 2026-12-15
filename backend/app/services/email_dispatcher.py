"""Background-Versand: tausende Mails über viele Sender-Accounts."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta

from sqlalchemy import func, select, update

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.email_campaign import CampaignStatus, EmailCampaign, EmailCampaignStep, EmailSender
from app.models.lead import Lead, LeadStatus
from app.models.email_queue import (
    EmailCampaignEnrollment,
    EmailOutbox,
    EmailSenderDailyUsage,
    EnrollmentStatus,
    OutboxStatus,
)
from app.models.sales_activity import ActivityType
from app.services.activity_service import log_activity
from app.services.campaign_scheduler_service import process_scheduled_campaigns
from app.services.job_scheduler_service import process_scheduled_jobs
from app.services.campaign_service import (
    advance_enrollment_after_send,
    in_send_window,
    load_campaign,
    schedule_pending_steps,
    complete_expired_campaign,
)
from app.core.exceptions import AppError
from app.services.billing_service import assert_mail_send_allowed, record_mail_sent
from app.services.email_transport import send_email
from app.services.email_sender_service import sender_send_error
from app.services.email_eligibility_service import recipient_send_error
from app.services.email_permission_service import with_unsubscribe_footer

log = logging.getLogger("leadfactory.dispatcher")
_dispatcher_task: asyncio.Task | None = None


async def process_outbox_batch(batch_size: int = 50) -> int:
    """Einen Versand-Durchlauf — von Scheduler oder manuell."""
    sent_count = 0
    async with AsyncSessionLocal() as db:
        try:
            n_jobs = await process_scheduled_jobs(db)
            if n_jobs:
                log.info("Started %s scheduled job(s)", n_jobs)
        except Exception:
            log.exception("scheduled collection tick failed")
            await db.rollback()

        # Email preview must not consume recipients or campaign steps, but the
        # independent collection scheduler must keep running in this mode.
        if settings.email_dispatch_mode.lower() == "dry_run":
            return 0

        try:
            n_sched = await process_scheduled_campaigns(db)
            if n_sched:
                log.info("Activated %s scheduled campaign(s)", n_sched)
        except Exception:
            log.exception("scheduled campaign tick failed")
            await db.rollback()

        result = await db.execute(
            select(EmailOutbox)
            .join(EmailCampaign, (EmailCampaign.id == EmailOutbox.campaign_id)
                  & (EmailCampaign.tenant_id == EmailOutbox.tenant_id))
            .where(
                EmailOutbox.status == OutboxStatus.PENDING,
                EmailOutbox.scheduled_at <= datetime.utcnow(),
                EmailCampaign.status == CampaignStatus.ACTIVE,
            )
            .order_by(EmailOutbox.scheduled_at.asc())
            .limit(batch_size)
        )
        rows = result.scalars().all()

        for row in rows:
            campaign = await load_campaign(db, row.campaign_id, row.tenant_id)
            if not campaign or campaign.status != CampaignStatus.ACTIVE:
                continue
            if await complete_expired_campaign(db, campaign):
                continue
            if not in_send_window(campaign, datetime.utcnow()):
                await _defer_outbox(db, row)
                continue
            if not await _campaign_under_daily_cap(db, campaign):
                await _defer_outbox(db, row)
                continue

            sender = await db.get(EmailSender, row.sender_id) if row.sender_id else None
            if not sender or not sender.is_active or sender.tenant_id != row.tenant_id:
                row.status = OutboxStatus.FAILED
                row.error_message = "Kein aktiver Absender"
                await db.commit()
                continue
            sender_error = await sender_send_error(db, sender, row.tenant_id)
            if sender_error:
                row.error_message = sender_error
                await _defer_outbox(db, row)
                continue
            if not await _sender_has_capacity(db, sender):
                await _defer_outbox(db, row)
                continue

            lead = await db.get(Lead, row.lead_id)
            error = await recipient_send_error(db, lead, row.tenant_id, row.to_email)
            enr_guard = await db.get(EmailCampaignEnrollment, row.enrollment_id)
            if not error and (
                not enr_guard
                or enr_guard.tenant_id != row.tenant_id
                or enr_guard.campaign_id != row.campaign_id
                or enr_guard.lead_id != row.lead_id
                or enr_guard.replied_at
                or enr_guard.status != EnrollmentStatus.ACTIVE
            ):
                error = "Enrollment fehlt, ist gesperrt oder gehört nicht zum Empfänger"
            if error:
                row.status = OutboxStatus.CANCELLED
                row.error_message = error
                if enr_guard and enr_guard.tenant_id == row.tenant_id:
                    enr_guard.status = EnrollmentStatus.PAUSED
                    enr_guard.next_send_at = None
                await db.commit()
                continue

            from_email = sender.from_email
            from_name = sender.from_name or ""

            try:
                await assert_mail_send_allowed(db, row.tenant_id, 1)
            except AppError:
                await _defer_outbox(db, row)
                continue

            try:
                html_with_footer, text_with_footer = with_unsubscribe_footer(
                    row.tenant_id, row.lead_id, row.to_email, row.body_html, row.body_text
                )
            except ValueError as exc:
                row.error_message = str(exc)
                await _defer_outbox(db, row)
                continue

            # The deadline may have passed while validating sender/permission.
            if await complete_expired_campaign(db, campaign):
                continue

            claim = await db.execute(
                update(EmailOutbox)
                .where(EmailOutbox.id == row.id, EmailOutbox.status == OutboxStatus.PENDING)
                .values(status=OutboxStatus.SENDING)
                .execution_options(synchronize_session=False)
            )
            if claim.rowcount != 1:
                await db.commit()
                continue
            row.status = OutboxStatus.SENDING
            await db.commit()

            delivery_metadata = {}
            ok, err = await send_email(
                to_email=row.to_email,
                from_email=from_email,
                from_name=from_name,
                subject=row.subject,
                body_html=html_with_footer,
                body_text=text_with_footer,
                delivery_metadata=delivery_metadata,
            )

            if ok:
                row.merge_snapshot = {**(row.merge_snapshot or {}), **delivery_metadata}
                row.status = OutboxStatus.SENT
                row.sent_at = datetime.utcnow()
                row.error_message = None
                await _increment_sender_usage(db, sender.id)
                await record_mail_sent(db, row.tenant_id, 1)
                sent_count += 1

                enr = await db.get(EmailCampaignEnrollment, row.enrollment_id)
                step = await db.get(EmailCampaignStep, row.step_id)
                if enr and step and campaign:
                    await advance_enrollment_after_send(
                        db, enr, campaign, step.step_order
                    )
                await log_activity(
                    db,
                    row.tenant_id,
                    row.lead_id,
                    ActivityType.EMAIL,
                    f"Kampagne: {row.subject[:120]}",
                    payload={"campaign_id": row.campaign_id, "outbox_id": row.id},
                )
            else:
                row.status = OutboxStatus.FAILED
                row.error_message = err

            await db.commit()

        campaigns = await db.execute(
            select(EmailCampaign.id, EmailCampaign.tenant_id).where(
                EmailCampaign.status == CampaignStatus.ACTIVE
            )
        )
        for cid, tid in campaigns.all():
            c = await load_campaign(db, cid, tid)
            if c:
                await schedule_pending_steps(db, c, tid)

    return sent_count


async def _defer_outbox(db, row) -> None:
    # Temporarily blocked rows move behind other due work instead of occupying
    # the global oldest-N batch forever. A competing worker's claim is untouched.
    await db.execute(update(EmailOutbox).where(
        EmailOutbox.id == row.id, EmailOutbox.status == OutboxStatus.PENDING,
    ).values(scheduled_at=datetime.utcnow() + timedelta(minutes=1)))
    await db.commit()


async def _campaign_under_daily_cap(db, campaign: EmailCampaign) -> bool:
    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    count = (
        await db.execute(
            select(func.count(EmailOutbox.id)).where(
                EmailOutbox.campaign_id == campaign.id,
                EmailOutbox.status == OutboxStatus.SENT,
                EmailOutbox.sent_at >= today_start,
            )
        )
    ).scalar() or 0
    return count < campaign.max_per_day


async def _sender_has_capacity(db, sender: EmailSender) -> bool:
    today = datetime.utcnow().strftime("%Y-%m-%d")
    result = await db.execute(
        select(EmailSenderDailyUsage).where(
            EmailSenderDailyUsage.sender_id == sender.id,
            EmailSenderDailyUsage.usage_date == today,
        )
    )
    usage = result.scalar_one_or_none()
    count = usage.sent_count if usage else 0
    return count < sender.daily_limit


async def _increment_sender_usage(db, sender_id: int) -> None:
    today = datetime.utcnow().strftime("%Y-%m-%d")
    result = await db.execute(
        select(EmailSenderDailyUsage).where(
            EmailSenderDailyUsage.sender_id == sender_id,
            EmailSenderDailyUsage.usage_date == today,
        )
    )
    row = result.scalar_one_or_none()
    if row:
        row.sent_count += 1
    else:
        db.add(
            EmailSenderDailyUsage(
                sender_id=sender_id,
                usage_date=today,
                sent_count=1,
            )
        )


async def _dispatcher_loop() -> None:
    interval = max(5, settings.email_dispatcher_interval_sec)
    while True:
        try:
            n = await process_outbox_batch()
            if n:
                log.info("Dispatched %s emails", n)
        except Exception:
            log.exception("dispatcher loop error")
        await asyncio.sleep(interval)


def start_email_dispatcher() -> None:
    global _dispatcher_task
    if not settings.email_dispatcher_enabled:
        return
    if _dispatcher_task and not _dispatcher_task.done():
        return
    _dispatcher_task = asyncio.create_task(_dispatcher_loop())
    log.info(
        "Email dispatcher started (mode=%s, interval=%ss)",
        settings.email_dispatch_mode,
        settings.email_dispatcher_interval_sec,
    )


def stop_email_dispatcher() -> None:
    global _dispatcher_task
    if _dispatcher_task:
        _dispatcher_task.cancel()
        _dispatcher_task = None
