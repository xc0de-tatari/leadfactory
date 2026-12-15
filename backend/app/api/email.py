"""Outreach: Kampagnen, Sequenzen, Multi-Sender, Anrede-Vorschau."""

from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.tenant import TenantContext, get_tenant_context, require_lead
from app.models.lead import Lead
from app.models.email_domain import DomainVerificationStatus
from app.models.email_campaign import (
    CampaignStatus,
    EmailCampaign,
    EmailCampaignStep,
    EmailSender,
)
from app.schemas.email_domain import (
    DomainSetupHelpResponse,
    SendingDomainCreate,
    SendingDomainResponse,
)
from app.schemas.email_campaign import (
    CampaignStepCreate,
    EmailCampaignCreate,
    EmailCampaignResponse,
    EmailCampaignUpdate,
    CampaignScheduleRequest,
    CampaignCalendarResponse,
    CampaignTestSendRequest,
    CampaignTestSendResponse,
    EmailPreviewRequest,
    EmailPreviewResponse,
    EmailSenderCreate,
    EmailSenderUpdate,
    EmailSenderResponse,
    SalutationPreviewRequest,
    SalutationPreviewResponse,
    ResolveRecipientsRequest,
    ResolveRecipientsResponse,
    EnsureRecipientsRequest,
    EnsureRecipientsResponse,
    ResolvedLeadItem,
)
from app.schemas.campaign_performance import (
    BlacklistRequest,
    CampaignPerformanceResponse,
    ScanSignalsResult,
)
from app.schemas.campaign_reply import (
    CampaignReplyHandleResult,
    CampaignReplyInbound,
    InboundUnmatchedAssign,
    InboundUnmatchedAssignResult,
    InboundUnmatchedItem,
)
from app.schemas.outreach_intelligence import (
    ApplyRecommendationsRequest,
    ApplyRecommendationsResult,
    OutreachIntelligenceResponse,
)
from app.services.campaign_performance_service import (
    get_campaign_performance,
    manual_blacklist_lead,
)
from app.services.outreach_intelligence_service import (
    apply_recommendations,
    get_outreach_intelligence,
    scan_and_refresh,
)
from app.services.campaign_activation_service import (
    activate_campaign_full,
    get_campaign_calendar,
    schedule_campaign,
)
from app.services.campaign_service import (
    cancel_campaign_pending,
    enroll_campaign_leads,
    get_campaign_stats,
    load_campaign,
    send_campaign_test_email,
)
from app.core.config import settings
from app.services.email_merge import TEMPLATE_VARIABLES, merge_email_parts
from app.services.email_dispatcher import process_outbox_batch
from app.services.email_domain_service import (
    add_domain,
    email_matches_verified_domain,
    list_domains,
    sync_domain,
)
from app.services.salutation import build_salutation, salutation_for_lead

router = APIRouter(prefix="/api/email", tags=["email"])


def _campaign_response(c: EmailCampaign, stats: Optional[dict] = None) -> EmailCampaignResponse:
    return EmailCampaignResponse(
        id=c.id,
        name=c.name,
        status=c.status.value,
        lead_filter=c.lead_filter or {},
        send_window_start=c.send_window_start,
        send_window_end=c.send_window_end,
        timezone=c.timezone,
        max_per_day=c.max_per_day,
        sender_ids=c.sender_ids or [],
        notes=c.notes,
        scheduled_start_at=c.scheduled_start_at,
        scheduled_end_at=c.scheduled_end_at,
        auto_activate=c.auto_activate if c.auto_activate is not None else True,
        planned_via=c.planned_via,
        created_at=c.created_at,
        updated_at=c.updated_at,
        steps=[
            {
                "id": s.id,
                "step_order": s.step_order,
                "delay_days": s.delay_days,
                "subject": s.subject,
                "body_html": s.body_html,
                "body_text": s.body_text,
            }
            for s in (c.steps or [])
        ],
        stats=stats,
    )


@router.get("/meta")
async def email_meta():
    return {
        "template_variables": TEMPLATE_VARIABLES,
        "default_body_template": (
            "<p>{{anrede_komma}}</p>\n"
            "<p>kurz und knapp: …</p>\n"
            "<p>Mit freundlichen Grüßen</p>"
        ),
        "salutation_help": (
            "Nutze {{anrede_komma}} am Anfang — nie „Sehr geehrte Damen und Herren“ hardcoden. "
            "Das System wählt automatisch Herr/Frau/Damen und Herren."
        ),
        "dispatch_mode": settings.email_dispatch_mode,
        "resend_configured": bool(settings.resend_api_key),
        "inbound_webhook_configured": bool(settings.resend_webhook_secret),
    }


@router.get("/inbound-setup")
async def inbound_setup(
    request: Request,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Resend Inbound: Webhook-URL für Dashboard-Konfiguration."""
    from app.services.inbound_unmatched_service import count_unmatched

    base = str(request.base_url).rstrip("/")
    unmatched = await count_unmatched(db, tenant.tenant_id)
    return {
        "webhook_url": f"{base}/api/webhooks/resend/inbound",
        "event_type": "email.received",
        "resend_api_configured": bool(settings.resend_api_key),
        "webhook_secret_configured": bool(settings.resend_webhook_secret),
        "unmatched_count": unmatched,
        "hint": (
            "Resend → Webhooks → email.received. Antworten landen in Sales Hub → Gewartet. "
            "Versand stoppt automatisch — kein Doppel-Spam."
        ),
    }


@router.get("/inbound-unmatched", response_model=List[InboundUnmatchedItem])
async def list_inbound_unmatched(
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    from app.services.inbound_unmatched_service import list_unmatched

    rows = await list_unmatched(db, tenant.tenant_id, limit=min(limit, 100))
    return [InboundUnmatchedItem(**r) for r in rows]


@router.post(
    "/inbound-unmatched/{unmatched_id}/assign",
    response_model=InboundUnmatchedAssignResult,
)
async def assign_inbound_unmatched(
    unmatched_id: int,
    data: InboundUnmatchedAssign,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    from app.services.inbound_unmatched_service import assign_unmatched_to_lead

    try:
        result = await assign_unmatched_to_lead(
            db,
            tenant_id=tenant.tenant_id,
            unmatched_id=unmatched_id,
            lead_id=data.lead_id,
            campaign_id=data.campaign_id,
        )
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
    return InboundUnmatchedAssignResult(**result)


@router.delete("/inbound-unmatched/{unmatched_id}", status_code=204)
async def dismiss_inbound_unmatched(
    unmatched_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    from app.services.inbound_unmatched_service import dismiss_unmatched

    ok = await dismiss_unmatched(db, tenant.tenant_id, unmatched_id)
    if not ok:
        raise HTTPException(404, "Eintrag nicht gefunden")


@router.get("/domains/help", response_model=DomainSetupHelpResponse)
async def domain_setup_help():
    return DomainSetupHelpResponse(
        outlook_gmail_note=(
            "Outlook- und Gmail-Nutzer können ihre Firmen-Adresse (@deinefirma.de) nutzen — "
            "auch wenn das Postfach bei Microsoft oder Google liegt. "
            "Es ist kein Login in Outlook/Gmail nötig. "
            "Private Adressen (@gmail.com / @outlook.com) sind für Kampagnen nicht geeignet."
        ),
        domain_strategy=[
            {
                "title": "Andere (ältere) Domain als Website",
                "recommendation": "empfohlen",
                "text": (
                    "Versand über eine separate oder ältere Domain/Subdomain (z. B. out.alte-marke.de) "
                    "schützt deine Haupt-Website-Domain. Gut, wenn die alte Domain sauberen Ruf hat."
                ),
            },
            {
                "title": "Gleiche Domain wie Website",
                "recommendation": "ok mit Vorsicht",
                "text": (
                    "Geht, aber bei viel Cold Outreach kann die Reputation der Hauptdomain leiden. "
                    "Besser Subdomain: mail.deinefirma.de."
                ),
            },
            {
                "title": "Brandneue Domain",
                "recommendation": "warm-up nötig",
                "text": (
                    "Alter allein bringt wenig — entscheidend sind DNS (SPF/DKIM), langsam steigendes Volumen "
                    "und saubere Listen. Neue Domains zuerst wenige Mails/Tag."
                ),
            },
        ],
        recipient_note=(
            "Die Domain des Empfängers (@gmx, @firma.de) beeinflusst Zustellung mit — "
            "entscheidend für dich bleiben Absender-Ruf, Inhalt und technische Einrichtung (SPF/DKIM)."
        ),
        setup_overview=(
            "So läuft es: Du legst hier deine Versand-Domain an. Die technische E-Mail-Infrastruktur "
            "läuft über Leadforge — du brauchst keinen eigenen Resend-Account und keinen API-Key."
        ),
        no_own_resend_note=(
            "Kein Resend-Konto nötig. Kein Webhook, den du selbst einrichten musst. "
            "Nur Domain + DNS bei deinem Anbieter (GoDaddy, IONOS, Cloudflare, Strato …)."
        ),
        dns_required_note=(
            "Die DNS-Einträge (SPF/DKIM) musst du einmal manuell bei deinem Domain-Anbieter eintragen — "
            "z. B. unter GoDaddy → DNS verwalten → Neuen Eintrag. Leadforge hat keinen Zugang zu deinem "
            "GoDaddy-Login. Kopiere Name und Wert aus dem Kasten unten, füge sie dort ein, speichere — "
            "danach wird der Status hier auf „Verifiziert“ (oft nach wenigen Minuten)."
        ),
        setup_steps=[
            {
                "step": 1,
                "title": "Domain hier eintragen",
                "text": "Oben deine Versand-Domain eingeben (z. B. mail.deinefirma.de) und auf „Anlegen“ klicken.",
            },
            {
                "step": 2,
                "title": "DNS bei GoDaddy / IONOS / Cloudflare eintragen",
                "text": (
                    "Unter deiner Domain erscheinen mehrere Zeilen (Typ, Name, Wert). "
                    "Jede Zeile einmal bei deinem DNS-Anbieter anlegen — Wert per Kopieren-Button übernehmen."
                ),
            },
            {
                "step": 3,
                "title": "Auf „Verifiziert“ warten",
                "text": (
                    "Wenn die Einträge stimmen, springt der Status auf „Verifiziert“. "
                    "Das kann einige Minuten dauern. „DNS prüfen“ oder die automatische Prüfung hilft."
                ),
            },
            {
                "step": 4,
                "title": "Absender-Account anlegen",
                "text": (
                    "Erst wenn „Verifiziert“ steht: unten E-Mail-Adresse auf dieser Domain anlegen "
                    "(z. B. hello@mail.deinefirma.de)."
                ),
            },
        ],
    )


@router.get("/domains", response_model=List[SendingDomainResponse])
async def get_sending_domains(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    rows = await list_domains(db, tenant.tenant_id)
    return [
        SendingDomainResponse(
            id=r.id,
            domain=r.domain,
            status=r.status.value,
            resend_domain_id=r.resend_domain_id,
            dns_records=r.dns_records or [],
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in rows
    ]


@router.post("/domains", response_model=SendingDomainResponse, status_code=201)
async def register_sending_domain(
    data: SendingDomainCreate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    if not settings.resend_api_key:
        raise HTTPException(
            503,
            "Resend ist noch nicht konfiguriert (RESEND_API_KEY). Versand läuft im Testmodus.",
        )
    try:
        row = await add_domain(db, tenant.tenant_id, data.domain)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return SendingDomainResponse(
        id=row.id,
        domain=row.domain,
        status=row.status.value,
        resend_domain_id=row.resend_domain_id,
        dns_records=row.dns_records or [],
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.post("/domains/{domain_id}/verify", response_model=SendingDomainResponse)
async def verify_sending_domain(
    domain_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    if not settings.resend_api_key:
        raise HTTPException(503, "RESEND_API_KEY fehlt")
    row = await sync_domain(db, domain_id, tenant.tenant_id)
    if not row:
        raise HTTPException(404, "Domain not found")
    return SendingDomainResponse(
        id=row.id,
        domain=row.domain,
        status=row.status.value,
        resend_domain_id=row.resend_domain_id,
        dns_records=row.dns_records or [],
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.post("/salutation/preview", response_model=SalutationPreviewResponse)
async def preview_salutation(
    data: SalutationPreviewRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    if data.lead_id:
        lead = await require_lead(db, data.lead_id, tenant.tenant_id)
        sal = salutation_for_lead(lead)
    else:
        sal = build_salutation(
            geschaeftsfuehrer=data.geschaeftsfuehrer,
            contact_name=data.contact_name,
            company_name=data.company_name,
        )
    return SalutationPreviewResponse(
        anrede=sal.anrede,
        anrede_komma=sal.anrede_komma,
        geschlecht=sal.geschlecht,
        vorname=sal.vorname,
        nachname=sal.nachname,
        reason=sal.reason,
    )


@router.post("/preview", response_model=EmailPreviewResponse)
async def preview_email(
    data: EmailPreviewRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    lead = await require_lead(db, data.lead_id, tenant.tenant_id)
    sender = None
    if data.sender_id is not None:
        sender = await db.get(EmailSender, data.sender_id)
        if not sender or sender.tenant_id != tenant.tenant_id:
            raise HTTPException(status_code=404, detail="Absender nicht gefunden")
    subj, html, text, ctx, sal = merge_email_parts(
        data.subject, data.body_html, data.body_text, lead, sender=sender
    )
    return EmailPreviewResponse(
        subject=subj,
        body_html=html,
        body_text=text,
        merge_context=ctx,
        salutation={
            "anrede": sal.anrede,
            "anrede_komma": sal.anrede_komma,
            "geschlecht": sal.geschlecht,
            "reason": sal.reason,
        },
    )


@router.post("/resolve-recipients", response_model=ResolveRecipientsResponse)
async def resolve_recipients(
    data: ResolveRecipientsRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """E-Mail-Adressen (CSV/Liste) → passende Leads in der Datenbank."""
    normalized: List[str] = []
    seen: set[str] = set()
    for raw in data.emails:
        addr = raw.strip().lower()
        if "@" not in addr or addr in seen:
            continue
        seen.add(addr)
        normalized.append(addr)
    if not normalized:
        return ResolveRecipientsResponse(leads=[], unmatched=[])

    result = await db.execute(
        select(Lead).where(
            Lead.tenant_id == tenant.tenant_id,
            or_(
                func.lower(Lead.email).in_(normalized),
                func.lower(Lead.contact_email).in_(normalized),
            ),
        )
    )
    leads = list(result.scalars().all())
    matched_addrs: set[str] = set()
    items: List[ResolvedLeadItem] = []
    for lead in leads:
        for addr in (lead.email, lead.contact_email):
            if addr:
                matched_addrs.add(addr.strip().lower())
        items.append(
            ResolvedLeadItem(
                id=lead.id,
                company_name=lead.company_name,
                email=lead.email,
                contact_email=lead.contact_email,
            )
        )
    unmatched = [e for e in normalized if e not in matched_addrs]
    return ResolveRecipientsResponse(leads=items, unmatched=unmatched)


@router.post("/ensure-recipients", response_model=EnsureRecipientsResponse)
async def ensure_recipients(
    data: EnsureRecipientsRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Name + E-Mail — Lead verknüpfen oder minimal anlegen (für Test- und Einzelversand)."""
    from app.services.campaign_recipient_service import ensure_campaign_recipients

    leads = await ensure_campaign_recipients(db, tenant.tenant_id, data.recipients)
    return EnsureRecipientsResponse(leads=leads)


@router.get("/campaigns", response_model=List[EmailCampaignResponse])
async def list_campaigns(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    result = await db.execute(
        select(EmailCampaign)
        .where(EmailCampaign.tenant_id == tenant.tenant_id)
        .options(selectinload(EmailCampaign.steps))
        .order_by(EmailCampaign.updated_at.desc())
    )
    out = []
    for c in result.scalars().all():
        stats = await get_campaign_stats(db, c.id, tenant.tenant_id)
        out.append(_campaign_response(c, stats))
    return out


@router.get("/campaigns/calendar", response_model=CampaignCalendarResponse)
async def campaigns_calendar(
    from_date: Optional[datetime] = Query(None, alias="from"),
    to_date: Optional[datetime] = Query(None, alias="to"),
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    now = datetime.utcnow()
    start = from_date or (now - timedelta(days=now.weekday()))
    end = to_date or (start + timedelta(days=6, hours=23, minutes=59))
    data = await get_campaign_calendar(
        db, tenant.tenant_id, from_date=start, to_date=end
    )
    return CampaignCalendarResponse(**data)


@router.get("/campaigns/{campaign_id}", response_model=EmailCampaignResponse)
async def get_campaign(
    campaign_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    c = await load_campaign(db, campaign_id, tenant.tenant_id)
    if not c:
        raise HTTPException(404, "Campaign not found")
    stats = await get_campaign_stats(db, c.id, tenant.tenant_id)
    return _campaign_response(c, stats)


@router.post("/campaigns", response_model=EmailCampaignResponse, status_code=201)
async def create_campaign(
    data: EmailCampaignCreate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    from app.services.outreach_limits import clamp_campaign_max_per_day

    campaign = EmailCampaign(
        tenant_id=tenant.tenant_id,
        name=data.name,
        lead_filter=data.lead_filter,
        send_window_start=data.send_window_start,
        send_window_end=data.send_window_end,
        timezone=data.timezone,
        max_per_day=clamp_campaign_max_per_day(data.max_per_day),
        sender_ids=data.sender_ids,
        notes=data.notes,
        scheduled_start_at=data.scheduled_start_at,
        scheduled_end_at=data.scheduled_end_at,
        auto_activate=data.auto_activate,
        planned_via=data.planned_via,
        status=CampaignStatus.DRAFT,
    )
    db.add(campaign)
    await db.flush()
    for step in data.steps:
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
    c = await load_campaign(db, campaign.id, tenant.tenant_id)
    return _campaign_response(c, await get_campaign_stats(db, campaign.id, tenant.tenant_id))


@router.put("/campaigns/{campaign_id}/steps", response_model=EmailCampaignResponse)
async def replace_campaign_steps(
    campaign_id: int,
    steps: List[CampaignStepCreate],
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    c = await load_campaign(db, campaign_id, tenant.tenant_id)
    if not c:
        raise HTTPException(404, "Campaign not found")
    await db.execute(
        delete(EmailCampaignStep).where(EmailCampaignStep.campaign_id == campaign_id)
    )
    for step in steps:
        db.add(
            EmailCampaignStep(
                campaign_id=campaign_id,
                step_order=step.step_order,
                delay_days=step.delay_days,
                subject=step.subject,
                body_html=step.body_html,
                body_text=step.body_text,
            )
        )
    await db.commit()
    c = await load_campaign(db, campaign_id, tenant.tenant_id)
    return _campaign_response(c, await get_campaign_stats(db, campaign_id, tenant.tenant_id))


@router.patch("/campaigns/{campaign_id}", response_model=EmailCampaignResponse)
async def update_campaign(
    campaign_id: int,
    data: EmailCampaignUpdate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    campaign = await db.get(EmailCampaign, campaign_id)
    if not campaign or campaign.tenant_id != tenant.tenant_id:
        raise HTTPException(404, "Campaign not found")
    if data.name is not None:
        campaign.name = data.name
    if data.status is not None:
        try:
            campaign.status = CampaignStatus(data.status)
        except ValueError:
            raise HTTPException(400, f"Invalid status: {data.status}")
    if data.lead_filter is not None:
        campaign.lead_filter = data.lead_filter
    if data.send_window_start is not None:
        campaign.send_window_start = data.send_window_start
    if data.send_window_end is not None:
        campaign.send_window_end = data.send_window_end
    if data.timezone is not None:
        campaign.timezone = data.timezone
    if data.max_per_day is not None:
        from app.services.outreach_limits import clamp_campaign_max_per_day

        campaign.max_per_day = clamp_campaign_max_per_day(data.max_per_day)
    if data.sender_ids is not None:
        campaign.sender_ids = data.sender_ids
    if data.notes is not None:
        campaign.notes = data.notes
    if data.scheduled_start_at is not None:
        campaign.scheduled_start_at = data.scheduled_start_at
    if data.scheduled_end_at is not None:
        campaign.scheduled_end_at = data.scheduled_end_at
    if data.auto_activate is not None:
        campaign.auto_activate = data.auto_activate
    await db.commit()
    c = await load_campaign(db, campaign_id, tenant.tenant_id)
    return _campaign_response(c, await get_campaign_stats(db, campaign_id, tenant.tenant_id))


@router.post("/campaigns/{campaign_id}/enroll")
async def campaign_enroll(
    campaign_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    c = await load_campaign(db, campaign_id, tenant.tenant_id)
    if not c:
        raise HTTPException(404, "Campaign not found")
    return await enroll_campaign_leads(db, c, tenant.tenant_id)


@router.post("/campaigns/{campaign_id}/activate")
async def campaign_activate(
    campaign_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        return await activate_campaign_full(db, campaign_id, tenant.tenant_id)
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/campaigns/{campaign_id}/schedule")
async def campaign_schedule(
    campaign_id: int,
    data: CampaignScheduleRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    try:
        return await schedule_campaign(
            db,
            campaign_id,
            tenant.tenant_id,
            scheduled_start_at=data.scheduled_start_at,
            scheduled_end_at=data.scheduled_end_at,
            auto_activate=data.auto_activate,
            sender_ids=data.sender_ids,
            enroll_now=data.enroll_now,
            max_per_day=data.max_per_day,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/campaigns/{campaign_id}/test-send", response_model=CampaignTestSendResponse)
async def campaign_test_send(
    campaign_id: int,
    data: CampaignTestSendRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    if not await load_campaign(db, campaign_id, tenant.tenant_id):
        raise HTTPException(404, "Campaign not found")
    try:
        result = await send_campaign_test_email(
            db,
            campaign_id,
            tenant.tenant_id,
            data.lead_id,
            step_order=data.step_order,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    return CampaignTestSendResponse(**result)


@router.post("/campaigns/{campaign_id}/cancel-queue")
async def campaign_cancel_queue(
    campaign_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    c = await load_campaign(db, campaign_id, tenant.tenant_id)
    if not c:
        raise HTTPException(404, "Campaign not found")
    return await cancel_campaign_pending(db, campaign_id, tenant.tenant_id)


@router.get("/campaigns/{campaign_id}/performance", response_model=CampaignPerformanceResponse)
async def campaign_performance(
    campaign_id: int,
    scan: bool = True,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    data = await get_campaign_performance(
        db, campaign_id, tenant.tenant_id, run_scan=scan
    )
    if not data:
        raise HTTPException(404, "Campaign not found")
    return CampaignPerformanceResponse(**data)


@router.get("/campaigns/{campaign_id}/intelligence", response_model=OutreachIntelligenceResponse)
async def campaign_intelligence(
    campaign_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    data = await get_outreach_intelligence(db, campaign_id, tenant.tenant_id)
    if not data:
        raise HTTPException(404, "Campaign not found")
    return OutreachIntelligenceResponse(**data)


@router.post("/campaigns/{campaign_id}/intelligence/scan", response_model=ScanSignalsResult)
async def campaign_intelligence_scan(
    campaign_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    result = await scan_and_refresh(db, campaign_id, tenant.tenant_id)
    if result.get("error") == "not_found":
        raise HTTPException(404, "Campaign not found")
    return ScanSignalsResult(**result)


@router.post(
    "/campaigns/{campaign_id}/intelligence/apply-recommendations",
    response_model=ApplyRecommendationsResult,
)
async def campaign_apply_recommendations(
    campaign_id: int,
    body: ApplyRecommendationsRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    c = await load_campaign(db, campaign_id, tenant.tenant_id)
    if not c:
        raise HTTPException(404, "Campaign not found")
    return ApplyRecommendationsResult(
        **await apply_recommendations(db, campaign_id, tenant.tenant_id, body.lead_ids)
    )


@router.post("/campaigns/{campaign_id}/scan-signals", response_model=ScanSignalsResult)
async def campaign_scan_signals(
    campaign_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    result = await scan_and_refresh(db, campaign_id, tenant.tenant_id)
    if result.get("error") == "not_found":
        raise HTTPException(404, "Campaign not found")
    return ScanSignalsResult(**result)


@router.post("/campaigns/{campaign_id}/blacklist")
async def campaign_blacklist_lead(
    campaign_id: int,
    body: BlacklistRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    ok = await manual_blacklist_lead(
        db, campaign_id, tenant.tenant_id, body.lead_id, body.note
    )
    if not ok:
        raise HTTPException(404, "Lead or campaign not found")
    return {"status": "blacklisted", "lead_id": body.lead_id}


@router.post("/campaigns/{campaign_id}/pause")
async def campaign_pause(
    campaign_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    c = await load_campaign(db, campaign_id, tenant.tenant_id)
    if not c:
        raise HTTPException(404, "Campaign not found")
    return await cancel_campaign_pending(db, campaign_id, tenant.tenant_id)


@router.delete("/campaigns/{campaign_id}", status_code=204)
async def delete_campaign(
    campaign_id: int,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    from app.models.email_campaign import CampaignStatus

    c = await load_campaign(db, campaign_id, tenant.tenant_id)
    if not c:
        raise HTTPException(404, "Campaign not found")
    if c.status == CampaignStatus.ACTIVE:
        await cancel_campaign_pending(db, campaign_id, tenant.tenant_id)
    await db.delete(c)
    await db.commit()


@router.post("/dispatch/run")
async def dispatch_run_now(
    tenant: TenantContext = Depends(get_tenant_context),
):
    n = await process_outbox_batch(100)
    return {"sent": n, "tenant": str(tenant.tenant_id)}


@router.get("/senders", response_model=List[EmailSenderResponse])
async def list_senders(
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    result = await db.execute(
        select(EmailSender)
        .where(EmailSender.tenant_id == tenant.tenant_id)
        .order_by(EmailSender.created_at.desc())
    )
    return [EmailSenderResponse.from_model(s) for s in result.scalars().all()]


@router.post("/senders", response_model=EmailSenderResponse, status_code=201)
async def create_sender(
    data: EmailSenderCreate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    domains = await list_domains(db, tenant.tenant_id)
    verified = [d for d in domains if d.status == DomainVerificationStatus.VERIFIED]
    if settings.email_dispatch_mode == "resend" and settings.resend_api_key:
        if not verified:
            raise HTTPException(
                400,
                "Zuerst eine Versand-Domain verifizieren (Outreach → Domains & Accounts).",
            )
        if not email_matches_verified_domain(data.from_email, domains):
            raise HTTPException(
                400,
                f"Absender muss zu einer verifizierten Domain gehören "
                f"({', '.join(d.domain for d in verified)}).",
            )
    elif verified and settings.resend_api_key:
        if not email_matches_verified_domain(data.from_email, domains):
            raise HTTPException(
                400,
                "E-Mail-Adresse passt nicht zu einer verifizierten Versand-Domain.",
            )

    provider = data.provider
    if settings.email_dispatch_mode == "resend" and settings.resend_api_key:
        provider = "resend"

    from app.services.outreach_limits import clamp_sender_daily_limit, default_sender_daily_limit

    limit = clamp_sender_daily_limit(
        data.daily_limit if data.daily_limit else default_sender_daily_limit()
    )

    sender = EmailSender(
        tenant_id=tenant.tenant_id,
        from_email=data.from_email,
        from_name=data.from_name,
        provider=provider,
        daily_limit=limit,
        signature_html=data.signature_html,
        signature_label=data.signature_label,
    )
    db.add(sender)
    await db.commit()
    await db.refresh(sender)
    return EmailSenderResponse.from_model(sender)


@router.patch("/senders/{sender_id}", response_model=EmailSenderResponse)
async def update_sender(
    sender_id: int,
    data: EmailSenderUpdate,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    sender = await db.get(EmailSender, sender_id)
    if not sender or sender.tenant_id != tenant.tenant_id:
        raise HTTPException(404, "Absender nicht gefunden")
    if data.from_name is not None:
        sender.from_name = data.from_name
    if data.daily_limit is not None:
        from app.services.outreach_limits import clamp_sender_daily_limit

        sender.daily_limit = clamp_sender_daily_limit(data.daily_limit)
    if data.is_active is not None:
        sender.is_active = data.is_active
    if data.signature_html is not None:
        sender.signature_html = data.signature_html.strip() or None
    if data.signature_label is not None:
        sender.signature_label = data.signature_label.strip() or None
    await db.commit()
    await db.refresh(sender)
    return EmailSenderResponse.from_model(sender)


@router.post("/campaigns/inbound-reply", response_model=CampaignReplyHandleResult)
async def inbound_campaign_reply(
    data: CampaignReplyInbound,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Eingehende Antwort (Webhook / manuell) → Sales Hub „Gewartet“ + Historie."""
    from app.services.campaign_reply_service import record_campaign_reply

    try:
        manual_key = None
        if data.lead_id and data.subject:
            manual_key = f"manual:{tenant.tenant_id}:{data.lead_id}:{data.subject[:80]}"
        result = await record_campaign_reply(
            db,
            tenant_id=tenant.tenant_id,
            from_email=data.from_email,
            subject=data.subject,
            body_text=data.body_text,
            body_html=data.body_html,
            lead_id=data.lead_id,
            campaign_id=data.campaign_id,
            received_at=data.received_at,
            source_key=manual_key,
        )
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
    return CampaignReplyHandleResult(
        ok=result["ok"],
        lead_id=result["lead_id"],
        reply_id=result["reply_id"],
        moved_to_waiting=result["moved_to_waiting"],
        is_auto_reply=result["is_auto_reply"],
        message=result["message"],
    )
