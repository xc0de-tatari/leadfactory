"""Öffentlicher Datenbank-Shop (Landing Page)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.billing.database_shop_pricing import MIN_QUANTITY, QUALITY_LABELS
from app.core.database import get_db
from app.core.exceptions import AppError
from app.models.database_order import DatabaseOrderStatus
from app.billing.shop_industries import all_shop_industries, shop_industry_groups_public
from app.schemas.database_shop import (
    ShopCheckoutRequest,
    ShopCheckoutResponse,
    ShopIndustryGroup,
    ShopMetaResponse,
    ShopOrderStatusResponse,
    ShopQuoteRequest,
    ShopQuoteResponse,
)
from app.services.billing_stripe_service import stripe_configured
from app.services.database_shop_service import (
    BUNDESLAENDER,
    POPULAR_INDUSTRIES,
    QUANTITY_PRESETS,
    build_shop_quote,
    get_catalog_stats,
    get_order_by_token,
    order_status_public,
)
from app.services.database_shop_stripe_service import create_database_shop_checkout
from app.services.shop_export_service import stream_shop_csv, shop_export_bytes

router = APIRouter(prefix="/api/shop", tags=["shop"])


@router.get("/meta", response_model=ShopMetaResponse)
async def shop_meta(db: AsyncSession = Depends(get_db)):
    catalog = await get_catalog_stats(db)
    return ShopMetaResponse(
        bundeslaender=BUNDESLAENDER,
        popular_industries=POPULAR_INDUSTRIES,
        industry_groups=[ShopIndustryGroup(**g) for g in shop_industry_groups_public()],
        all_industries=all_shop_industries(),
        quantity_presets=QUANTITY_PRESETS,
        min_quantity=MIN_QUANTITY,
        stripe_configured=stripe_configured(),
        catalog_total_leads=catalog["total"],
        catalog_with_email=catalog["with_email"],
        quality_tiers=[
            {
                "id": "basis",
                "label": QUALITY_LABELS["basis"],
                "description": "Firmendaten und vorhandene Kontaktdaten",
            },
            {
                "id": "email",
                "label": QUALITY_LABELS["email"],
                "description": "Mit vorhandener E-Mail-Adresse",
                "recommended": True,
            },
            {
                "id": "premium",
                "label": QUALITY_LABELS["premium"],
                "description": "E-Mail, Telefon, GF — höchster Lead Score",
            },
        ],
    )


@router.post("/quote", response_model=ShopQuoteResponse)
async def shop_quote(body: ShopQuoteRequest, db: AsyncSession = Depends(get_db)):
    try:
        data = await build_shop_quote(
            db,
            industry=body.industry,
            bundesland=body.bundesland,
            city=body.city,
            quantity=body.quantity,
            quality_tier=body.quality_tier,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return ShopQuoteResponse(**data)


@router.post("/checkout", response_model=ShopCheckoutResponse)
async def shop_checkout(body: ShopCheckoutRequest, db: AsyncSession = Depends(get_db)):
    try:
        order, url = await create_database_shop_checkout(
            db,
            checkout_request_id=str(body.checkout_request_id),
            industry=body.industry,
            bundesland=body.bundesland,
            city=body.city,
            quantity=body.quantity,
            quality_tier=body.quality_tier,
            customer_email=body.customer_email,
            customer_name=body.customer_name,
            customer_company=body.customer_company,
            expected_price_eur_cents=body.expected_price_eur_cents,
            terms_version=body.terms_version,
            terms_accepted=body.terms_accepted,
            immediate_delivery=body.immediate_delivery,
            withdrawal_acknowledged=body.withdrawal_acknowledged,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except AppError:
        raise
    return ShopCheckoutResponse(checkout_url=url, order_number=order.order_number)


@router.get("/orders/{token}/status", response_model=ShopOrderStatusResponse)
async def shop_order_status(token: str, db: AsyncSession = Depends(get_db)):
    order = await get_order_by_token(db, token)
    if not order:
        raise HTTPException(404, "Bestellung nicht gefunden")
    return ShopOrderStatusResponse(**order_status_public(order))


@router.get("/orders/{token}/download")
async def shop_order_download(token: str, db: AsyncSession = Depends(get_db), format: Literal['csv', 'xlsx', 'json'] = 'csv'):
    order = await get_order_by_token(db, token)
    if not order:
        raise HTTPException(404, "Bestellung nicht gefunden")
    if order.status != DatabaseOrderStatus.READY.value:
        raise HTTPException(409, "Download noch nicht bereit")
    if order.download_expires_at and order.download_expires_at < datetime.utcnow():
        raise HTTPException(410, "Download-Link abgelaufen")

    rows = (order.filters_json or {}).get("_shop_snapshot")
    if not rows or len(rows) != order.deliver_quantity:
        raise HTTPException(409, "Bestellung muss vor dem Download geprüft werden")

    filename = f"leadfactory_{order.order_number}.{format}"
    headers = {"Content-Disposition": f'attachment; filename="{filename}"',
               "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
    if format != 'csv':
        content, media_type = shop_export_bytes(rows, format)
        return Response(content=content, media_type=media_type, headers=headers)

    return StreamingResponse(
        stream_shop_csv(rows),
        media_type="text/csv; charset=utf-8",
        headers=headers,
    )
