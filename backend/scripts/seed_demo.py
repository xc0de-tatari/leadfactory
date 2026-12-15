"""Legt einen Demo-Workspace mit fiktiven Beispiel-Leads an (lokale Entwicklung).

Aufruf (im Ordner backend/, mit aktivem venv):
    python -m scripts.seed_demo            # Slug aus DEFAULT_TENANT_SLUG, sonst "demo"
    python -m scripts.seed_demo --slug acme --leads 40

Alle Firmen, Personen und Domains sind frei erfunden (Domains enden auf .example).
"""
from __future__ import annotations

import argparse
import asyncio
import os
import random

import httpx
from sqlalchemy import select

from app.core.database import AsyncSessionLocal, init_db
from app.main import app
from app.models.tenant import Tenant
from app.services.billing_service import activate_tenant_plan

CITIES = [("Frankfurt am Main", "60311", "Hessen"), ("München", "80331", "Bayern"), ("Hamburg", "20095", "Hamburg"),
          ("Köln", "50667", "Nordrhein-Westfalen"), ("Stuttgart", "70173", "Baden-Württemberg"), ("Leipzig", "04109", "Sachsen"),
          ("Düsseldorf", "40213", "Nordrhein-Westfalen"), ("Hannover", "30159", "Niedersachsen"), ("Berlin", "10117", "Berlin")]
INDUSTRIES = {
    "Spedition & Logistik": ["Nordlicht Logistik", "Rheinkurier", "Alpenfracht", "Hansa Cargo Service", "Elbe Transport"],
    "Handwerk": ["Malerbetrieb Sonnberg", "Elektro Weidmann", "Dachbau Kessler", "Sanitär Horn"],
    "IT & Software": ["Pixelwerk Digital", "Codehafen Systems", "Datenbrücke Solutions", "Wolkenwerk IT"],
    "Gastronomie": ["Café Lindenhof", "Trattoria Bellavista", "Brauhaus am Markt"],
    "Immobilien": ["Stadtquartier Immobilien", "Westend Wohnen"],
    "Gesundheit": ["Physio Balance", "Zahnwerk am Park"],
    "Einzelhandel": ["Feinkost Brandt", "Radhaus Süd", "Buchladen Seitenwind"],
}
FIRST = ["Jonas", "Lea", "Mats", "Sophie", "Elias", "Mia", "Paul", "Hannah", "Felix", "Clara"]
LAST = ["Becker", "Wagner", "Schulz", "Hoffmann", "Koch", "Richter", "Klein", "Wolf", "Neumann", "Braun"]
LEGAL = ["GmbH", "GmbH & Co. KG", "UG (haftungsbeschränkt)", "e.K.", "AG"]


def _domain(name: str) -> str:
    t = name.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"), (" & ", "-"), (" ", "-")):
        t = t.replace(a, b)
    return f"{t}.example"


async def ensure_tenant(slug: str) -> None:
    await init_db()
    async with AsyncSessionLocal() as db:
        tenant = (await db.execute(select(Tenant).where(Tenant.slug == slug))).scalar_one_or_none()
        if tenant is None:
            tenant = Tenant(slug=slug, name="Demo Workspace")
            db.add(tenant)
        activate_tenant_plan(tenant, "agency")
        await db.commit()


async def seed_leads(slug: str, count: int) -> int:
    random.seed(7)
    names = [(ind, n) for ind, ns in INDUSTRIES.items() for n in ns][:count]
    created = 0
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://seed") as client:
        for industry, name in names:
            city, plz, state = random.choice(CITIES)
            first, last = random.choice(FIRST), random.choice(LAST)
            legal = random.choice(LEGAL)
            dom = _domain(name)
            body = {
                "company_name": f"{name} {legal}", "legal_form": legal, "industry": industry,
                "website": f"https://www.{dom}", "email": f"info@{dom}",
                "phone": f"+49 {random.randint(30, 911)} {random.randint(100000, 9999999)}",
                "contact_name": f"{first} {last}", "contact_role": "Geschäftsführung", "geschaeftsfuehrer": f"{first} {last}",
                "street": f"Hauptstraße {random.randint(1, 120)}", "postal_code": plz, "city": city, "bundesland": state,
                "country": "DE", "employee_range": random.choice(["1-9", "10-49", "50-249"]),
                "status": random.choice(["new", "new", "contacted", "qualified"]), "tags": [industry.split()[0]],
            }
            r = await client.post("/api/leads", json=body, headers={"X-Tenant-Slug": slug})
            created += r.status_code < 300
    return created


async def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--slug", default=os.getenv("DEFAULT_TENANT_SLUG", "demo"))
    p.add_argument("--leads", type=int, default=25)
    a = p.parse_args()
    await ensure_tenant(a.slug)
    n = await seed_leads(a.slug, a.leads)
    print(f"✓ Workspace '{a.slug}' bereit · {n} Demo-Leads angelegt")


if __name__ == "__main__":
    asyncio.run(main())
