"""Plan-Limits, Paywall, Bonus-Credits und Verbrauch."""

from __future__ import annotations

from calendar import monthrange
from datetime import date, datetime
from typing import Optional, Tuple
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.billing.plans import COLLECTION_JOB_TYPES, PENDING_PLAN_SLUG, PLANS, PlanDefinition, get_plan
from app.core.config import settings
from app.core.exceptions import AppError
from app.models.job import JobType
from app.models.tenant import Tenant


def _first_day_of_month(d: date) -> date:
    return d.replace(day=1)


def _plan_for_tenant(tenant: Tenant) -> PlanDefinition:
    slug = tenant.plan_slug if tenant.plan_slug in PLANS else "starter"
    return get_plan(slug)


def discover_capacity(tenant: Tenant, plan: PlanDefinition) -> Tuple[int, int, int]:
    """(monatlich übrig, bonus übrig, gesamt übrig)"""
    monthly_left = max(0, plan.discover_per_month - int(tenant.discover_used or 0))
    bonus_left = max(0, int(tenant.bonus_discover_credits or 0))
    return monthly_left, bonus_left, monthly_left + bonus_left


def mail_capacity(tenant: Tenant, plan: PlanDefinition) -> Tuple[int, int, int]:
    monthly_left = max(0, plan.mails_per_month - int(tenant.mails_sent_period or 0))
    bonus_left = max(0, int(tenant.bonus_mail_credits or 0))
    return monthly_left, bonus_left, monthly_left + bonus_left


async def _load_tenant(db: AsyncSession, tenant_id: UUID) -> Tenant:
    tenant = await db.get(Tenant, tenant_id)
    if not tenant:
        raise AppError("Workspace nicht gefunden", code="tenant_not_found", status_code=404)
    return tenant


def assert_billing_active(tenant: Tenant) -> None:
    if tenant.stripe_subscription_id and (
        tenant.stripe_subscription_status != "active" or not tenant.subscription_period_end
        or tenant.subscription_period_end <= datetime.utcnow()
    ):
        tenant.billing_active = False
    if tenant.billing_active:
        return
    raise AppError(
        "Bitte wähle einen Plan und schließe die Zahlung ab, um LeadFactory zu nutzen.",
        code="billing_inactive",
        status_code=402,
        details={"plan_slug": tenant.plan_slug},
    )


async def ensure_billing_period(db: AsyncSession, tenant: Tenant) -> Tenant:
    if tenant.stripe_subscription_id:
        # Stripe invoice/subscription events renew the paid quota period.
        if tenant.stripe_subscription_status != "active" or not tenant.subscription_period_end or tenant.subscription_period_end <= datetime.utcnow():
            tenant.billing_active = False
        return tenant
    today = date.today()
    period_start = tenant.billing_period_start
    if period_start is None:
        tenant.billing_period_start = _first_day_of_month(today)
        tenant.discover_used = 0
        tenant.mails_sent_period = 0
        await db.flush()
        return tenant

    if period_start.year == today.year and period_start.month == today.month:
        return tenant

    tenant.billing_period_start = _first_day_of_month(today)
    tenant.discover_used = 0
    tenant.mails_sent_period = 0
    await db.flush()
    return tenant


def init_pending_billing(tenant: Tenant) -> None:
    tenant.plan_slug = PENDING_PLAN_SLUG
    tenant.billing_active = False
    tenant.trial_ends_at = None
    tenant.billing_period_start = _first_day_of_month(date.today())
    tenant.discover_used = 0
    tenant.mails_sent_period = 0
    tenant.bonus_discover_credits = 0
    tenant.bonus_mail_credits = 0
    tenant.welcome_credits_granted = False


def activate_tenant_plan(tenant: Tenant, plan_slug: str) -> PlanDefinition:
    if plan_slug not in PLANS:
        raise AppError("Unbekannter Plan", code="invalid_plan", status_code=400)
    plan = get_plan(plan_slug)
    tenant.plan_slug = plan_slug
    tenant.billing_active = True
    tenant.trial_ends_at = None
    tenant.billing_period_start = _first_day_of_month(date.today())
    tenant.discover_used = 0
    tenant.mails_sent_period = 0
    if not tenant.welcome_credits_granted:
        tenant.bonus_discover_credits = plan.welcome_bonus_discover
        tenant.bonus_mail_credits = plan.welcome_bonus_mails
        tenant.welcome_credits_granted = True
    return plan


async def assert_collection_job_allowed(
    db: AsyncSession,
    tenant_id: UUID,
    job_type: JobType,
) -> None:
    if job_type.value not in COLLECTION_JOB_TYPES:
        return

    tenant = await _load_tenant(db, tenant_id)
    assert_billing_active(tenant)
    tenant = await ensure_billing_period(db, tenant)
    plan = _plan_for_tenant(tenant)
    _m_left, _b_left, total = discover_capacity(tenant, plan)

    if total <= 0:
        raise AppError(
            f"Discover-Kontingent aufgebraucht ({plan.discover_per_month} / Monat "
            f"+ Bonus-Credits). Upgrade oder neuer Monat.",
            code="plan_discover_limit",
            status_code=402,
            details={
                "discover_used": tenant.discover_used,
                "discover_limit": plan.discover_per_month,
                "bonus_discover": tenant.bonus_discover_credits,
                "plan_slug": tenant.plan_slug,
            },
        )


async def consume_discover_job(db: AsyncSession, tenant_id: UUID, job_type: JobType) -> None:
    if job_type.value not in COLLECTION_JOB_TYPES:
        return
    tenant = await _load_tenant(db, tenant_id)
    tenant = await ensure_billing_period(db, tenant)
    plan = _plan_for_tenant(tenant)
    monthly_left, bonus_left, _ = discover_capacity(tenant, plan)

    if monthly_left > 0:
        tenant.discover_used = int(tenant.discover_used or 0) + 1
    elif bonus_left > 0:
        tenant.bonus_discover_credits = int(tenant.bonus_discover_credits or 0) - 1
    await db.flush()


async def assert_mail_send_allowed(db: AsyncSession, tenant_id: UUID, count: int = 1) -> None:
    tenant = await _load_tenant(db, tenant_id)
    assert_billing_active(tenant)
    tenant = await ensure_billing_period(db, tenant)
    plan = _plan_for_tenant(tenant)
    _m_left, _b_left, total = mail_capacity(tenant, plan)
    if count > total:
        raise AppError(
            f"E-Mail-Kontingent erreicht ({plan.mails_per_month:,} / Monat + Bonus-Credits).",
            code="plan_mail_limit",
            status_code=402,
            details={
                "mails_sent": tenant.mails_sent_period,
                "mails_limit": plan.mails_per_month,
                "bonus_mails": tenant.bonus_mail_credits,
                "plan_slug": tenant.plan_slug,
            },
        )


async def record_mail_sent(db: AsyncSession, tenant_id: UUID, count: int = 1) -> None:
    if settings.email_dispatch_mode == "dry_run" or count <= 0:
        return
    tenant = await _load_tenant(db, tenant_id)
    tenant = await ensure_billing_period(db, tenant)
    plan = _plan_for_tenant(tenant)
    monthly_left, bonus_left, _ = mail_capacity(tenant, plan)
    remaining = count
    if monthly_left > 0:
        take = min(monthly_left, remaining)
        tenant.mails_sent_period = int(tenant.mails_sent_period or 0) + take
        remaining -= take
    if remaining > 0 and bonus_left > 0:
        take = min(bonus_left, remaining)
        tenant.bonus_mail_credits = int(tenant.bonus_mail_credits or 0) - take
    await db.flush()


def _period_end_label(period_start: Optional[date]) -> str:
    if not period_start:
        return ""
    last_day = monthrange(period_start.year, period_start.month)[1]
    end = period_start.replace(day=last_day)
    return end.strftime("%d.%m.%Y")


async def build_usage_payload(db: AsyncSession, tenant_id: UUID) -> dict:
    tenant = await _load_tenant(db, tenant_id)
    tenant = await ensure_billing_period(db, tenant)
    plan = _plan_for_tenant(tenant) if tenant.billing_active else get_plan("growth")
    if not tenant.billing_active:
        plan = get_plan("growth")

    m_disc, b_disc, t_disc = discover_capacity(tenant, plan) if tenant.billing_active else (0, 0, 0)
    m_mail, b_mail, t_mail = mail_capacity(tenant, plan) if tenant.billing_active else (0, 0, 0)

    return {
        "billing_active": bool(tenant.billing_active),
        "has_billing_customer": bool(tenant.stripe_customer_id),
        "subscription_status": tenant.stripe_subscription_status or (
            "legacy_unverified" if tenant.billing_active else "none"
        ),
        "plan_slug": tenant.plan_slug,
        "effective_plan_slug": tenant.plan_slug if tenant.billing_active else PENDING_PLAN_SLUG,
        "plan_label": plan.label if tenant.billing_active else "Plan wählen",
        "price_eur_month": plan.price_eur_month,
        "billing_period_start": tenant.billing_period_start.isoformat() if tenant.billing_period_start else None,
        "period_ends_label": (tenant.subscription_period_end.strftime("%d.%m.%Y")
                              if tenant.subscription_period_end else _period_end_label(tenant.billing_period_start)),
        "discover_used": int(tenant.discover_used or 0),
        "discover_limit": plan.discover_per_month if tenant.billing_active else 0,
        "discover_monthly_remaining": m_disc,
        "bonus_discover_remaining": b_disc if tenant.billing_active else 0,
        "discover_total_remaining": t_disc,
        "mails_sent": int(tenant.mails_sent_period or 0),
        "mails_limit": plan.mails_per_month if tenant.billing_active else 0,
        "mails_monthly_remaining": m_mail,
        "bonus_mails_remaining": b_mail if tenant.billing_active else 0,
        "mails_total_remaining": t_mail,
        "max_users": plan.max_users,
        "welcome_bonus_discover": plan.welcome_bonus_discover,
        "welcome_bonus_mails": plan.welcome_bonus_mails,
    }
