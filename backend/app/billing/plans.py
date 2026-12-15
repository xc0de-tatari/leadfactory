"""LeadFactory Pläne — großzügige Inklusiv-Credits, Ziel >90 % Deckungsbeitrag bei typischer Nutzung."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional

# Variable Kosten (blended): ~0,35 €/Discover-Lauf, ~0,001 €/E-Mail.
# Bei ~20 % typischer Auslastung der Inklusiv-Leistung → >90 % Marge auf den Planpreis.


@dataclass(frozen=True)
class PlanDefinition:
    slug: str
    label: str
    price_eur_month: int
    discover_per_month: int
    mails_per_month: int
    welcome_bonus_discover: int
    welcome_bonus_mails: int
    max_users: int
    tagline: str
    featured: bool = False
    badge: Optional[str] = None


PLANS: Dict[str, PlanDefinition] = {
    "starter": PlanDefinition(
        slug="starter",
        label="Starter",
        price_eur_month=79,
        discover_per_month=22,
        mails_per_month=5_500,
        welcome_bonus_discover=10,
        welcome_bonus_mails=2_500,
        max_users=1,
        tagline="Solo-Vertrieb & Freelancer",
    ),
    "growth": PlanDefinition(
        slug="growth",
        label="Growth",
        price_eur_month=149,
        discover_per_month=50,
        mails_per_month=16_000,
        welcome_bonus_discover=18,
        welcome_bonus_mails=8_000,
        max_users=5,
        tagline="Teams & E-Mail-Marketing",
        featured=True,
        badge="Empfohlen",
    ),
    "agency": PlanDefinition(
        slug="agency",
        label="Agency",
        price_eur_month=289,
        discover_per_month=110,
        mails_per_month=45_000,
        welcome_bonus_discover=40,
        welcome_bonus_mails=20_000,
        max_users=15,
        tagline="Agenturen & hohes Volumen",
    ),
}

PENDING_PLAN_SLUG = "pending"

COLLECTION_JOB_TYPES = frozenset({"google_places", "impressum_scan"})


def get_plan(slug: str) -> PlanDefinition:
    return PLANS.get(slug) or PLANS["starter"]


def plan_for_public(slug: str) -> dict:
    p = get_plan(slug)
    return {
        "slug": p.slug,
        "label": p.label,
        "price_eur_month": p.price_eur_month,
        "discover_per_month": p.discover_per_month,
        "mails_per_month": p.mails_per_month,
        "welcome_bonus_discover": p.welcome_bonus_discover,
        "welcome_bonus_mails": p.welcome_bonus_mails,
        "max_users": p.max_users,
        "tagline": p.tagline,
        "featured": p.featured,
        "badge": p.badge,
    }


def all_plans_public() -> list[dict]:
    order = ("starter", "growth", "agency")
    return [plan_for_public(s) for s in order]
