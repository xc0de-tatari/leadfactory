"""Datenbank-Shop — Angebot, Bestellung, Fulfillment."""

from __future__ import annotations

import logging
from html import escape
import re
import secrets
import uuid
from datetime import datetime, timedelta
from typing import Any, Optional

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.billing.database_shop_pricing import (
    MIN_QUANTITY,
    QUALITY_LABELS,
    calculate_shop_price,
)
from app.billing.shop_industries import (
    shop_db_industry_values,
    shop_exclude_industries_for_selection,
    shop_industry_match_terms,
)
from app.core.config import settings
from app.models.database_order import DatabaseOrder, DatabaseOrderStatus
from app.models.lead import Lead, LeadStatus
from app.models.tenant import Tenant
from app.schemas.lead import LeadFilter
from app.services.email_transport import send_email
from app.services.lead_service import duplicate_keep_condition, apply_filters, tenant_leads
from app.services.shop_export_service import snapshot_row

log = logging.getLogger("leadfactory.shop")

BUNDESLAENDER = [
    "Baden-Württemberg",
    "Bayern",
    "Berlin",
    "Brandenburg",
    "Bremen",
    "Hamburg",
    "Hessen",
    "Mecklenburg-Vorpommern",
    "Niedersachsen",
    "Nordrhein-Westfalen",
    "Rheinland-Pfalz",
    "Saarland",
    "Sachsen",
    "Sachsen-Anhalt",
    "Schleswig-Holstein",
    "Thüringen",
]

POPULAR_INDUSTRIES = [
    "Handwerk",
    "Elektriker",
    "Software",
    "Gastronomie",
    "Immobilien",
    "Marketing",
    "Logistik",
    "Bau",
    "Steuerberater",
    "Arzt",
    "Einzelhandel",
    "Produktion",
]

QUANTITY_PRESETS = [25, 50, 100, 250, 500, 1000]


def _mask_name(value: Optional[str]) -> Optional[str]:
    if not value or not value.strip():
        return None
    s = value.strip()
    if len(s) <= 3:
        return s[0] + "**"
    return f"{s[:3]}***{s[-1]}"


def _mask_email(value: Optional[str]) -> Optional[str]:
    if not value or "@" not in value:
        return None
    local, domain = value.split("@", 1)
    if len(local) <= 1:
        masked_local = "*"
    else:
        masked_local = local[0] + "***"
    return f"{masked_local}@{domain}"


def build_shop_filters(
    *,
    industry: str,
    bundesland: Optional[str],
    city: Optional[str],
    quality_tier: str,
) -> LeadFilter:
    tier = quality_tier if quality_tier in ("basis", "email", "premium") else "basis"
    industry_terms = shop_industry_match_terms(industry)
    db_industries = shop_db_industry_values(industry)
    filters = LeadFilter(
        branche_terms=None if db_industries else industry_terms,
        industry=db_industries,
        exclude_industry=shop_exclude_industries_for_selection(industry),
        bundesland=[bundesland] if bundesland else None,
        city=[city.strip()] if city and city.strip() else None,
        exclude_archived=True,
        exclude_duplicates=True,
        sort_by="lead_score",
        sort_order="desc",
        page_size=5,
    )
    if tier == "email":
        filters.has_email = True
    elif tier == "premium":
        filters.has_email = True
        filters.min_score = 45
        filters.has_phone = True
    return filters


async def get_catalog_tenant(db: AsyncSession) -> Tenant:
    slug = settings.shop_catalog_tenant_slug.strip()
    if not slug:
        raise ValueError("Shop-Katalog ist nicht konfiguriert")
    row = (
        await db.execute(select(Tenant).where(Tenant.slug == slug))
    ).scalar_one_or_none()
    if not row:
        raise ValueError(f"Katalog-Mandant '{slug}' nicht gefunden")
    return row


async def get_catalog_stats(db: AsyncSession) -> dict[str, int]:
    """Anzahl importierter Shop-Leads (ohne Archiv, ohne E-Mail-Duplikate)."""
    try:
        tenant = await get_catalog_tenant(db)
    except ValueError:
        return {"total": 0, "with_email": 0}
    scoped = and_(Lead.tenant_id == tenant.id, catalog_inventory_condition(),
                  duplicate_keep_condition(tenant.id))
    has_email_expr = or_(func.length(func.trim(Lead.email)) > 0, func.length(func.trim(Lead.contact_email)) > 0)
    row = (
        await db.execute(
            select(
                func.count(Lead.id),
                func.count(Lead.id).filter(has_email_expr),
            ).where(scoped)
        )
    ).one()
    return {
        "total": int(row[0] or 0),
        "with_email": int(row[1] or 0),
    }


async def build_shop_quote(
    db: AsyncSession,
    *,
    industry: str,
    bundesland: Optional[str],
    city: Optional[str],
    quantity: int,
    quality_tier: str,
) -> dict[str, Any]:
    industry = (industry or "").strip()
    if len(industry) < 2:
        raise ValueError("Bitte Branche angeben (mind. 2 Zeichen)")

    if quality_tier not in QUALITY_LABELS:
        raise ValueError("Unbekannte Datenqualität")
    if quantity < MIN_QUANTITY or quantity > 10_000:
        raise ValueError(f"Bestellmenge muss zwischen {MIN_QUANTITY} und 10.000 liegen")
    if bundesland and bundesland not in BUNDESLAENDER:
        raise ValueError("Ungültiges Bundesland")
    if any(c in (city or "") for c in ("%", "_")):
        raise ValueError("Bitte einen Stadtnamen ohne Platzhalter eingeben")
    tenant = await get_catalog_tenant(db)
    filters = build_shop_filters(industry=industry, bundesland=bundesland, city=city, quality_tier=quality_tier)
    query = _catalog_query(tenant.id, filters, quality_tier)
    available = int((await db.execute(select(func.count()).select_from(query.order_by(None).subquery()))).scalar() or 0)
    preview = list((await db.execute(query.limit(5))).scalars().all())
    pricing = calculate_shop_price(quantity, available_count=available, quality_tier=quality_tier)
    return {
        "industry": industry, "bundesland": bundesland, "city": city,
        "quality_tier": pricing.quality_tier, "quality_label": QUALITY_LABELS[quality_tier],
        "quantity_requested": quantity, "available_count": available,
        "quantity_deliverable": min(quantity, available),
        "price_eur": pricing.price_eur, "price_eur_cents": pricing.price_eur_cents,
        "per_lead_eur": pricing.per_lead_eur, "unit_price_eur": pricing.unit_price_eur,
        "can_checkout": available >= quantity, "shortage": available < quantity,
        "preview": [{"company_name": _mask_name(row.company_name), "city": row.city,
                     "bundesland": row.bundesland, "industry": row.industry,
                     "has_email": bool((row.email or "").strip() or (row.contact_email or "").strip()),
                     "has_phone": bool((row.phone or "").strip()), "lead_score": row.lead_score or 0}
                    for row in preview],
        "min_quantity": MIN_QUANTITY, "catalog_display": f"{available:,}".replace(",", "."),
    }


def catalog_resale_condition():
    """Deny by default: source visibility alone never grants resale rights."""
    return and_(Lead.resale_approved.is_(True),
                func.length(func.trim(Lead.resale_license_reference)) > 0)


def catalog_inventory_condition():
    return and_(catalog_resale_condition(), Lead.archived_at.is_(None),
                Lead.status == LeadStatus.NEW,
                Lead.country.in_(["Deutschland", "Germany", "DE", "DEU"]),
                or_(Lead.industry.is_(None), Lead.industry != "test"))


def _catalog_query(tenant_id, filters, quality_tier):
    query = apply_filters(tenant_leads(tenant_id), filters, tenant_id).where(
        catalog_inventory_condition(),
    )
    if quality_tier in ("email", "premium"):
        query = query.where(or_(func.length(func.trim(Lead.email)) > 0,
                               func.length(func.trim(Lead.contact_email)) > 0))
    if quality_tier == "premium":
        query = query.where(func.length(func.trim(Lead.phone)) > 0,
                            func.length(func.trim(Lead.geschaeftsfuehrer)) > 0)
    return query.order_by(Lead.id.asc())


def _order_number() -> str:
    stamp = datetime.utcnow().strftime("%y%m%d")
    suffix = secrets.token_hex(3).upper()
    return f"LF-{stamp}-{suffix}"


def _normalize_email(email: str) -> str:
    e = email.strip().lower()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", e):
        raise ValueError("Ungültige E-Mail-Adresse")
    return e


async def create_shop_order(
    db: AsyncSession,
    *,
    industry: str,
    bundesland: Optional[str],
    city: Optional[str],
    quantity: int,
    quality_tier: str,
    customer_email: str,
    customer_name: Optional[str] = None,
    customer_company: Optional[str] = None,
    expected_price_eur_cents: Optional[int] = None,
    checkout_request_id: Optional[str] = None,
) -> DatabaseOrder:
    quote = await build_shop_quote(
        db,
        industry=industry,
        bundesland=bundesland,
        city=city,
        quantity=quantity,
        quality_tier=quality_tier,
    )
    if quote["quantity_requested"] < MIN_QUANTITY:
        raise ValueError(f"Mindestbestellung: {MIN_QUANTITY} Leads.")

    if expected_price_eur_cents is not None and expected_price_eur_cents != quote["price_eur_cents"]:
        raise ValueError("Der Preis hat sich geändert. Bitte Angebot erneut laden.")
    tenant = await get_catalog_tenant(db)
    filters = build_shop_filters(
        industry=industry,
        bundesland=bundesland,
        city=city,
        quality_tier=quality_tier,
    )
    if not quote["can_checkout"]:
        raise ValueError(f"Nur {quote['available_count']} passende Datensätze verfügbar. Bitte Bestellmenge anpassen.")
    rows = list((await db.execute(_catalog_query(tenant.id, filters, quality_tier).limit(quantity))).scalars().all())
    if len(rows) != quantity:
        raise ValueError("Der Bestand hat sich geändert. Bitte Angebot erneut laden.")
    actual_available = quote["available_count"]
    deliverable = quantity
    saved_filters = filters.model_dump(mode="json")
    saved_filters["_catalog_tenant_id"] = str(tenant.id)
    saved_filters["_resale_evidence"] = [
        {"lead_id": row.id, "source": row.source.value,
         "license_reference": row.resale_license_reference,
         "reviewed_by": row.resale_reviewed_by,
         "reviewed_at": row.resale_reviewed_at.isoformat() if row.resale_reviewed_at else None}
        for row in rows
    ]
    saved_filters["_shop_snapshot"] = [snapshot_row(row, quality_tier) for row in rows]

    order = DatabaseOrder(
        checkout_request_id=checkout_request_id,
        order_number=_order_number(),
        customer_email=_normalize_email(customer_email),
        customer_name=(customer_name or "").strip() or None,
        customer_company=(customer_company or "").strip() or None,
        industry=industry.strip(),
        bundesland=bundesland,
        city=(city or "").strip() or None,
        quantity_requested=quote["quantity_requested"],
        quality_tier=quality_tier,
        filters_json=saved_filters,
        lead_ids_json=[row.id for row in rows],
        available_count=int(actual_available),
        deliver_quantity=deliverable,
        price_eur_cents=quote["price_eur_cents"],
        download_token=secrets.token_urlsafe(32),
        status=DatabaseOrderStatus.PENDING_PAYMENT.value,
    )
    db.add(order)
    await db.flush()
    return order


async def get_order_by_token(db: AsyncSession, token: str) -> Optional[DatabaseOrder]:
    if not token or len(token) < 16:
        return None
    return (
        await db.execute(select(DatabaseOrder).where(DatabaseOrder.download_token == token))
    ).scalar_one_or_none()


FULFILLMENT_LEASE = timedelta(minutes=5)


def _recoverable_order(now, *, include_failed=False):
    states = [DatabaseOrder.status == DatabaseOrderStatus.PAID.value,
              and_(DatabaseOrder.status == DatabaseOrderStatus.FULFILLING.value,
                   or_(DatabaseOrder.fulfillment_lease_expires_at.is_(None),
                       DatabaseOrder.fulfillment_lease_expires_at <= now))]
    if include_failed:
        states.append(and_(DatabaseOrder.status == DatabaseOrderStatus.FAILED.value,
                           DatabaseOrder.paid_at.is_not(None)))
    return or_(*states)


async def fulfill_database_order(db: AsyncSession, order_id: uuid.UUID, *, notify=True,
                                 retry_failed=False) -> bool:
    """Claim atomically; expired workers cannot overwrite a newer worker's result."""
    now = datetime.utcnow()
    claim = secrets.token_hex(24)
    result = await db.execute(update(DatabaseOrder).where(
        DatabaseOrder.id == order_id, _recoverable_order(now, include_failed=retry_failed),
    ).values(status=DatabaseOrderStatus.FULFILLING.value, fulfillment_claim_token=claim,
             fulfillment_lease_expires_at=now + FULFILLMENT_LEASE)
      .execution_options(synchronize_session=False))
    await db.commit()
    if result.rowcount != 1:
        return False
    order = await db.get(DatabaseOrder, order_id, populate_existing=True)
    owned = and_(DatabaseOrder.id == order_id, DatabaseOrder.fulfillment_claim_token == claim,
                 DatabaseOrder.status == DatabaseOrderStatus.FULFILLING.value)
    try:
        snapshot = (order.filters_json or {}).get("_shop_snapshot")
        if not snapshot or len(snapshot) != order.deliver_quantity:
            raise ValueError("Bestellung enthält keinen vollständigen geprüften Datenbestand. Manuelle Prüfung erforderlich.")
        evidence = (order.filters_json or {}).get("_resale_evidence")
        if not isinstance(evidence, list) or len(evidence) != order.deliver_quantity or any(
            not isinstance(item, dict) or not str(item.get("license_reference") or "").strip()
            for item in evidence
        ):
            raise ValueError("Nachweis der Weiterverkaufsrechte fehlt. Manuelle Prüfung erforderlich.")
        result = await db.execute(update(DatabaseOrder).where(owned).values(
            status=DatabaseOrderStatus.READY.value, fulfilled_at=now,
            download_expires_at=now + timedelta(days=30), error_message=None,
            fulfillment_claim_token=None, fulfillment_lease_expires_at=None)
            .execution_options(synchronize_session=False))
        await db.commit()
        await db.refresh(order)
    except Exception as exc:
        await db.rollback()
        log.exception("Shop fulfillment failed %s", order_id)
        result = await db.execute(update(DatabaseOrder).where(owned).values(
            status=DatabaseOrderStatus.FAILED.value, error_message=str(exc)[:500],
            fulfillment_claim_token=None, fulfillment_lease_expires_at=None)
            .execution_options(synchronize_session=False))
        await db.commit()
        await db.refresh(order)
        if notify and result.rowcount == 1:
            try:
                await _notify_admin_failure(order, str(exc))
            except Exception:
                log.exception("Shop failure notification failed for %s", order_id)
        return False
    if result.rowcount != 1:
        return False
    if notify:
        await send_order_confirmation(db, order_id)
    log.info("Shop order fulfilled %s (%s leads)", order.order_number, len(snapshot))
    return True


async def recover_database_orders(db: AsyncSession, *, notify=False, include_failed=False,
                                  limit=100) -> int:
    """Operator recovery for paid orders or abandoned leases; no payments are created."""
    ids = list((await db.execute(select(DatabaseOrder.id).where(
        _recoverable_order(datetime.utcnow(), include_failed=include_failed)
    ).order_by(DatabaseOrder.created_at).limit(limit))).scalars())
    recovered = 0
    for order_id in ids:
        recovered += bool(await fulfill_database_order(db, order_id, notify=notify,
                                                       retry_failed=include_failed))
    return recovered


async def send_order_confirmation(db: AsyncSession, order_id: uuid.UUID) -> bool:
    """Persist provider acceptance separately from downloads. Dry runs are never delivery.

    Expired sending claims require operator reconciliation: an unknown provider
    outcome must not silently generate another confirmation.
    """
    if settings.email_dispatch_mode.lower() not in {"resend", "ses"}:
        return False
    claim = secrets.token_hex(24)
    now = datetime.utcnow()
    result = await db.execute(update(DatabaseOrder).where(
        DatabaseOrder.id == order_id, DatabaseOrder.status == "ready",
        DatabaseOrder.paid_at.is_not(None),
        DatabaseOrder.confirmation_status.in_(["pending", "failed"]),
    ).values(confirmation_status="sending", confirmation_claim=claim,
             confirmation_lease_until=now + FULFILLMENT_LEASE,
             confirmation_attempts=DatabaseOrder.confirmation_attempts + 1)
      .execution_options(synchronize_session=False))
    await db.commit()
    if result.rowcount != 1:
        return False
    order = await db.get(DatabaseOrder, order_id, populate_existing=True)
    state, error = "accepted", None
    try:
        await _send_order_emails(order)
    except Exception:
        state, error = "unknown", "Versandergebnis unklar. Vor Wiederholung im Versanddienst prüfen."
        log.warning("Shop confirmation requires reconciliation for %s", order_id)
    await db.execute(update(DatabaseOrder).where(
        DatabaseOrder.id == order_id, DatabaseOrder.confirmation_claim == claim,
    ).values(confirmation_status=state, confirmation_error=error,
             confirmation_sent_at=now if state == "accepted" else None,
             confirmation_claim=None, confirmation_lease_until=None)
      .execution_options(synchronize_session=False))
    await db.commit()
    await db.refresh(order)
    return state == "accepted"


async def retry_order_confirmations(db: AsyncSession, *, limit=100) -> int:
    ids = list((await db.execute(select(DatabaseOrder.id).where(
        DatabaseOrder.status == "ready", DatabaseOrder.paid_at.is_not(None),
        DatabaseOrder.confirmation_status.in_(["pending", "failed"]),
    ).order_by(DatabaseOrder.created_at).limit(limit))).scalars())
    sent = 0
    for order_id in ids:
        sent += bool(await send_order_confirmation(db, order_id))
    return sent


async def mark_order_paid(db: AsyncSession, order_id: uuid.UUID, stripe_session_id: str) -> None:
    # Conditional update prevents a concurrent webhook reverting READY to PAID.
    await db.execute(update(DatabaseOrder).where(
        DatabaseOrder.id == order_id,
        DatabaseOrder.status.in_([DatabaseOrderStatus.PENDING_PAYMENT.value,
                                 DatabaseOrderStatus.FAILED.value]),
        DatabaseOrder.stripe_session_id == stripe_session_id,
    ).values(status=DatabaseOrderStatus.PAID.value,
             paid_at=func.coalesce(DatabaseOrder.paid_at, datetime.utcnow()))
      .execution_options(synchronize_session=False))
    await db.commit()
    await fulfill_database_order(db, order_id)


def order_status_public(order: DatabaseOrder) -> dict[str, Any]:
    return {
        "order_number": order.order_number,
        "status": order.status,
        "confirmation_status": order.confirmation_status or "pending",
        "customer_email": order.customer_email,
        "industry": order.industry,
        "bundesland": order.bundesland,
        "city": order.city,
        "quality_tier": order.quality_tier,
        "quality_label": QUALITY_LABELS.get(order.quality_tier, order.quality_tier),
        "quantity_deliverable": order.deliver_quantity,
        "price_eur": round(order.price_eur_cents / 100, 2),
        "download_ready": order.status == DatabaseOrderStatus.READY.value and (not order.download_expires_at or order.download_expires_at >= datetime.utcnow()),
        "download_token": order.download_token if order.status == DatabaseOrderStatus.READY.value else None,
        "download_expires_at": order.download_expires_at,
        "error_message": "Die Bereitstellung muss geprüft werden. Bitte kontaktieren Sie uns mit Ihrer Bestellnummer." if order.error_message else None,
    }


def _shop_from_email() -> tuple[str, str]:
    raw = (settings.shop_from_email or settings.welcome_email_from or settings.email_from_default or "").strip()
    if not raw:
        return "LeadFactory", "hello@leadfactory.example"
    if "<" in raw and ">" in raw:
        name, rest = raw.split("<", 1)
        addr = rest.split(">", 1)[0].strip()
        return name.strip() or "LeadFactory", addr
    return "LeadFactory", raw


async def _send_order_emails(order: DatabaseOrder) -> None:
    base = settings.app_public_url.rstrip("/")
    download_url = f"{base}/datenbank/erfolg?t={order.download_token}"
    price = f"{order.price_eur_cents / 100:.2f}".replace(".", ",")

    region = order.city or order.bundesland or "Deutschland"
    spec = f"{order.industry} · {region} · {order.deliver_quantity} Leads · {QUALITY_LABELS.get(order.quality_tier, order.quality_tier)}"

    from app.services.consumer_checkout import acceptance_confirmation
    consent_confirmation = acceptance_confirmation(order)
    safe_consent = escape(consent_confirmation).replace("\n", "<br>")
    safe_spec = escape(spec)
    customer_html = f"""
    <div style="font-family:system-ui,sans-serif;color:#e2e8f0;background:#0f172a;padding:32px;">
      <h1 style="color:#fff;">Ihre B2B-Datenbank ist bereit</h1>
      <p>Bestellung <strong>{order.order_number}</strong> — {safe_spec}</p>
      <p>Gesamtbetrag (brutto): <strong>{price} €</strong></p>
      <p>{safe_consent}</p>
      <p><a href="{download_url}" style="display:inline-block;background:#237e70;color:#fff;padding:12px 24px;border-radius:12px;text-decoration:none;font-weight:600;">Bestellung und Downloads öffnen</a></p>
      <p style="font-size:12px;color:#94a3b8;">Download-Frist: {order.download_expires_at.strftime('%d.%m.%Y') if order.download_expires_at else 'siehe Bestellseite'}.</p>
    </div>
    """
    from_name, from_email = _shop_from_email()
    accepted, _error = await send_email(
        to_email=order.customer_email,
        from_email=from_email,
        from_name=from_name,
        subject=f"Ihre LeadFactory Datenbank {order.order_number} — Download bereit",
        body_html=customer_html,
        body_text=f"Ihre Datenbank {order.order_number} ist bereit. {spec}. Gesamtbetrag (brutto): {price} EUR.\n{consent_confirmation}\nDownload: {download_url}",
    )
    if not accepted:
        # Transport false includes caught provider timeouts; acceptance is unknown.
        raise RuntimeError("Confirmation outcome requires reconciliation")

    admin = settings.shop_admin_email.strip()
    if admin:
        admin_html = f"""
        <div style="font-family:system-ui,sans-serif;">
          <h2>Neue Datenbank-Bestellung</h2>
          <p><strong>{order.order_number}</strong> — {price} €</p>
          <p>Kunde: {escape(order.customer_email)}<br>{escape(order.customer_name or '')} {escape(order.customer_company or '')}</p>
          <p>{safe_spec}</p>
          <p>Leads: {order.deliver_quantity} (verfügbar waren {order.available_count})</p>
        </div>
        """
        try:
            await send_email(
                to_email=admin,
                from_email=from_email,
                from_name=from_name,
                subject=f"[LeadFactory Shop] {order.order_number} — {price} €",
                body_html=admin_html,
                body_text=f"Neue Bestellung {order.order_number} — {spec} — {order.customer_email}",
            )
        except Exception:
            log.warning("Admin notification failed for %s", order.order_number)


async def _notify_admin_failure(order: DatabaseOrder, error: str) -> None:
    admin = settings.shop_admin_email.strip()
    if not admin:
        return
    from_name, from_email = _shop_from_email()
    await send_email(
        to_email=admin,
        from_email=from_email,
        from_name=from_name,
        subject=f"[LeadFactory Shop FEHLER] {order.order_number}",
        body_html=f"<p>Fulfillment fehlgeschlagen: {escape(error)}</p><p>{order.order_number}</p>",
        body_text=f"Fulfillment fehlgeschlagen: {error}",
    )
