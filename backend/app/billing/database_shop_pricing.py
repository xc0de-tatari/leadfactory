"""Datenbank-Shop — Preislogik (marktfähig, hohe Marge auf Bestand)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

QualityTier = Literal["basis", "email", "premium"]

MIN_QUANTITY = 5
MAX_QUANTITY = 10_000
MIN_PRICE_EUR = 19.0

QUALITY_MULTIPLIER: dict[str, float] = {
    "basis": 1.0,
    "email": 1.3,
    "premium": 1.5,
}

QUALITY_LABELS: dict[str, str] = {
    "basis": "Basis",
    "email": "Mit E-Mail",
    "premium": "Premium",
}


@dataclass(frozen=True)
class ShopPriceQuote:
    quantity_requested: int
    quantity_deliverable: int
    available_count: int
    unit_price_eur: float
    quality_tier: str
    quality_multiplier: float
    subtotal_eur: float
    price_eur: float
    price_eur_cents: int
    per_lead_eur: float


def _unit_price_eur(quantity: int) -> float:
    if quantity >= 2500:
        return 0.05
    if quantity >= 1000:
        return 0.06
    if quantity >= 500:
        return 0.08
    if quantity >= 250:
        return 0.10
    return 0.12


def calculate_shop_price(
    quantity_requested: int,
    *,
    available_count: int,
    quality_tier: str = "basis",
) -> ShopPriceQuote:
    qty_req = max(MIN_QUANTITY, min(int(quantity_requested), MAX_QUANTITY))
    available = max(0, int(available_count))
    deliverable = min(qty_req, available)

    tier = quality_tier if quality_tier in QUALITY_MULTIPLIER else "basis"
    mult = QUALITY_MULTIPLIER[tier]
    unit = _unit_price_eur(qty_req)
    # Marginal bands: adding one lead can never make the total cheaper.
    remaining = qty_req
    subtotal = 0.0
    for band_size, band_price in ((249, .12), (250, .10), (500, .08), (1500, .06), (7501, .05)):
        count = min(remaining, band_size)
        subtotal += count * band_price
        remaining -= count
        if remaining <= 0:
            break
    subtotal *= mult
    price = max(MIN_PRICE_EUR, subtotal)
    price = round(price, 2)
    per_lead = round(price / qty_req, 4) if qty_req else 0.0

    return ShopPriceQuote(
        quantity_requested=qty_req,
        quantity_deliverable=deliverable,
        available_count=available,
        unit_price_eur=unit,
        quality_tier=tier,
        quality_multiplier=mult,
        subtotal_eur=round(subtotal, 2),
        price_eur=price,
        price_eur_cents=int(round(price * 100)),
        per_lead_eur=per_lead,
    )
