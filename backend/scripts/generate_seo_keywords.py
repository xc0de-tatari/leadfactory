#!/usr/bin/env python3
"""
Generiert Keyword-Listen (intern) + Top-700 Content-Seiten + Kategorie-Hubs.

Usage:
  cd backend && python scripts/generate_seo_keywords.py

Outputs:
  docs/seo/keywords.csv (intern)
  frontend/public/seo/pages-top700.json
  frontend/public/seo/hubs.json
  frontend/public/seo/sitemap-leads.xml
"""

from __future__ import annotations

import csv
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(SCRIPTS))

from app.billing.shop_industries import SHOP_INDUSTRY_GROUPS, all_shop_industries  # noqa: E402

from seo_page_content import (  # noqa: E402
    BRANCHEN_GROUP_INTROS,
    LOESUNG_PILLAR_INTROS,
    ContentInput,
    build_editorial_content,
    hub_article_card,
    hub_article_title,
)

DOCS_SEO = ROOT / "docs" / "seo"
PUBLIC_SEO = ROOT / "frontend" / "public" / "seo"
GENERATED = ROOT / "frontend" / "src" / "seo" / "generated"
BASE_URL = "https://leadfactory.example"

BUNDESLAENDER = [
    "Baden-Württemberg", "Bayern", "Berlin", "Brandenburg", "Bremen", "Hamburg",
    "Hessen", "Mecklenburg-Vorpommern", "Niedersachsen", "Nordrhein-Westfalen",
    "Rheinland-Pfalz", "Saarland", "Sachsen", "Sachsen-Anhalt",
    "Schleswig-Holstein", "Thüringen",
]

BL_SHORT = {
    "Baden-Württemberg": "BW", "Bayern": "Bayern", "Berlin": "Berlin",
    "Brandenburg": "Brandenburg", "Bremen": "Bremen", "Hamburg": "Hamburg",
    "Hessen": "Hessen", "Mecklenburg-Vorpommern": "MV", "Niedersachsen": "Niedersachsen",
    "Nordrhein-Westfalen": "NRW", "Rheinland-Pfalz": "RLP", "Saarland": "Saarland",
    "Sachsen": "Sachsen", "Sachsen-Anhalt": "Sachsen-Anhalt",
    "Schleswig-Holstein": "SH", "Thüringen": "Thüringen",
}

CITIES = [
    "Berlin", "Hamburg", "München", "Köln", "Frankfurt am Main", "Stuttgart",
    "Düsseldorf", "Leipzig", "Dortmund", "Essen", "Bremen", "Dresden", "Hannover",
    "Nürnberg", "Duisburg", "Bochum", "Wuppertal", "Bielefeld", "Bonn", "Münster",
    "Mannheim", "Karlsruhe", "Augsburg", "Wiesbaden", "Aachen", "Mönchengladbach",
    "Gelsenkirchen", "Braunschweig", "Chemnitz", "Kiel", "Freiburg", "Halle",
    "Magdeburg", "Mainz", "Lübeck", "Erfurt", "Rostock", "Kassel", "Potsdam",
    "Saarbrücken", "Hamm", "Oldenburg", "Osnabrück", "Heidelberg", "Darmstadt",
    "Regensburg", "Ingolstadt", "Würzburg", "Ulm", "Göttingen", "Pforzheim",
    "Reutlingen", "Koblenz", "Jena", "Trier", "Erlangen", "Siegen", "Hildesheim",
    "Salzgitter", "Cottbus", "Gera", "Kaiserslautern", "Schwerin", "Iserlohn",
    "Ludwigshafen", "Tübingen", "Flensburg", "Villingen-Schwenningen", "Konstanz",
    "Wolfsburg", "Bottrop", "Remscheid", "Heilbronn", "Paderborn", "Offenbach",
    "Bremerhaven", "Fürth", "Recklinghausen", "Görlitz", "Celle", "Rosenheim",
]

SERVICES = [
    ("email_marketing", "E-Mail Marketing B2B", 95),
    ("email_marketing", "B2B E-Mail Marketing", 94),
    ("email_marketing", "E-Mail Marketing Service", 92),
    ("email_marketing", "Cold Email Deutschland", 90),
    ("email_marketing", "B2B Cold Email", 88),
    ("email_marketing", "E-Mail Outreach B2B", 87),
    ("email_marketing", "B2B Newsletter Leads", 75),
    ("email_marketing", "E-Mail Sequenzen B2B", 86),
    ("email_marketing", "Outreach Software B2B", 85),
    ("datenbank", "Firmendatenbank Deutschland", 96),
    ("datenbank", "B2B Datenbank", 95),
    ("datenbank", "Firmenadressen kaufen", 97),
    ("datenbank", "Adressliste B2B kaufen", 93),
    ("datenbank", "Firmenliste Excel Download", 91),
    ("datenbank", "B2B Adressen CSV", 89),
    ("datenbank", "Firmendaten Download", 88),
    ("datenbank", "Datenbank Service B2B", 84),
    ("discover", "Google Business Leads", 94),
    ("discover", "Google Maps Leads", 91),
    ("discover", "Google Places Leads Deutschland", 88),
    ("discover", "Discover Leads", 82),
    ("discover", "Lead Generation Google", 86),
    ("discover", "Firmen finden Google Maps", 80),
    ("impressum", "Impressum Leads", 90),
    ("impressum", "Impressum Scraper B2B", 78),
    ("impressum", "Impressum Kontaktdaten Firmen", 76),
    ("sales", "Sales Hub B2B", 83),
    ("sales", "B2B Vertrieb Software", 85),
    ("sales", "Pipeline Management B2B", 79),
    ("sales", "Lead Management B2B", 84),
    ("ki", "KI Lead Generation", 88),
    ("ki", "KI Vertrieb B2B", 86),
    ("ki", "KI Agent Vertrieb", 80),
    ("ki", "Automatisierung B2B Vertrieb", 82),
    ("platform", "Lead Intelligence Plattform", 87),
    ("platform", "B2B Revenue Engine", 75),
    ("platform", "Lead Generation Software Deutschland", 92),
    ("platform", "B2B Lead Software", 90),
    ("platform", "Neukundengewinnung B2B Software", 88),
    ("platform", "Direktmarketing B2B Software", 81),
    ("import_export", "Lead Export CSV", 77),
    ("import_export", "B2B Lead Import", 76),
    ("import_export", "CRM Export Leads", 74),
    ("gruppen", "Lead Gruppierung B2B", 72),
    ("gruppen", "Zielgruppen Segmentierung B2B", 73),
]

SERVICE_MODIFIERS = [
    "Software", "Tool", "Plattform", "Anbieter", "Agentur", "Service",
    "Deutschland", "Preis", "Kosten", "Alternative", "Vergleich",
    "Excel Download", "CSV Download", "Sofort Download",
]

INDUSTRY_TEMPLATES = [
    ("branchen_datenbank", "{industry} Firmenliste kaufen", 92),
    ("branchen_datenbank", "B2B Datenbank {industry}", 91),
    ("branchen_datenbank", "Firmenadressen {industry} kaufen", 90),
    ("branchen_datenbank", "{industry} Adressliste Deutschland", 88),
    ("branchen_datenbank", "{industry} Firmendatenbank", 87),
    ("branchen_datenbank", "{industry} Leads kaufen", 89),
    ("branchen_datenbank", "{industry} B2B Leads", 86),
    ("branchen_datenbank", "Firmenliste {industry} Excel", 85),
    ("branchen_datenbank", "{industry} Kontaktliste B2B", 84),
    ("branchen_datenbank", "Datenbank {industry} Deutschland", 88),
    ("branchen_datenbank", "{industry} E-Mail Liste", 83),
    ("branchen_datenbank", "{industry} Firmenadressen Download", 82),
    ("branchen_leads", "{industry} Neukundengewinnung", 78),
    ("branchen_leads", "Leads {industry} finden", 80),
    ("branchen_leads", "{industry} Kaltakquise Liste", 77),
    ("branchen_leads", "{industry} Vertrieb Leads", 79),
    ("branchen_region", "{industry} {region} Firmenliste", 85),
    ("branchen_region", "B2B Leads {industry} {region}", 84),
    ("branchen_region", "{industry} {region} Adressen", 83),
    ("branchen_region", "Firmen {industry} {region}", 80),
    ("branchen_stadt", "{industry} {city} Leads", 82),
    ("branchen_stadt", "Firmenliste {industry} {city}", 81),
    ("branchen_stadt", "{industry} {city} Firmenadressen", 80),
    ("branchen_email", "E-Mail Marketing {industry}", 79),
    ("branchen_email", "{industry} E-Mail Marketing Liste", 78),
    ("branchen_google", "Google Leads {industry}", 77),
    ("branchen_google", "{industry} Google Business Leads", 76),
]

REGION_TEMPLATES = [
    ("region_datenbank", "Firmenadressen {region} kaufen", 86),
    ("region_datenbank", "B2B Leads {region}", 85),
    ("region_datenbank", "Firmendatenbank {region}", 84),
    ("region_datenbank", "Adressliste {region} B2B", 82),
    ("region_datenbank", "Firmenliste {region} Excel", 80),
    ("region_leads", "Neukundengewinnung {region} B2B", 78),
    ("region_leads", "B2B Vertrieb {region}", 77),
]

CITY_TEMPLATES = [
    ("stadt_datenbank", "Firmenadressen {city}", 84),
    ("stadt_datenbank", "B2B Leads {city}", 83),
    ("stadt_datenbank", "Firmenliste {city} kaufen", 82),
    ("stadt_datenbank", "Adressliste {city} B2B", 80),
    ("stadt_leads", "Neukundengewinnung {city}", 76),
]

INTENT_TEMPLATES = [
    ("intent", "Wie finde ich {industry} Kunden", 74),
    ("intent", "{industry} Kaltakquise Tipps", 70),
    ("intent", "B2B Leads {industry} generieren", 72),
    ("intent", "{industry} Firmen finden", 73),
]

HANDWERK_SPECIAL = [
    "Handwerker Datenbank", "Handwerk Firmenliste", "Handwerker Adressen kaufen",
    "Handwerker Leads Deutschland", "Handwerker B2B Liste", "Meisterbetrieb Adressliste",
    "Handwerk E-Mail Marketing", "Handwerker Neukundengewinnung",
    "Elektriker Firmenliste", "Installateur Leads", "Maler Adressliste kaufen",
    "Dachdecker B2B Leads", "SHK Betrieb Firmenliste",
]

LOGISTIK_SPECIAL = [
    "Logistik Firmenliste", "Spedition Adressen kaufen", "Logistik B2B Leads",
    "Transport Unternehmen Datenbank", "Spedition Leads Deutschland",
    "Logistik E-Mail Marketing", "Fuhrunternehmen Firmenliste",
]

GASTRO_SPECIAL = [
    "Restaurant Firmenliste", "Gastronomie Adressen kaufen", "Restaurant Leads",
    "Gastro B2B Datenbank", "Hotel Firmenadressen", "Catering Firmenliste",
    "Restaurant E-Mail Marketing", "Gastronomie Neukundengewinnung",
]


def slugify(text: str) -> str:
    t = text.lower().strip()
    repl = {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "&": "und"}
    for a, b in repl.items():
        t = t.replace(a, b)
    t = re.sub(r"[^a-z0-9]+", "-", t)
    return t.strip("-")[:120]


@dataclass
class KeywordRow:
    keyword: str
    slug: str
    category: str
    page_type: str
    priority: int
    industry: str = ""
    region: str = ""
    city: str = ""
    service: str = ""


@dataclass
class SeoPage:
    slug: str
    keyword: str  # intern / URL-Zuordnung, nicht prominent in der UI
    title: str
    h1: str
    meta_description: str
    category: str
    hub: str
    page_type: str
    priority: int
    industry: str = ""
    region: str = ""
    city: str = ""
    service: str = ""
    intro: str = ""
    sections: list = field(default_factory=list)
    faq: list = field(default_factory=list)
    related: list = field(default_factory=list)  # [{slug, label}]


PUBLIC_HUBS: dict[str, dict] = {
    "branchen": {
        "title": "Firmenlisten nach Branche",
        "kicker": "Branchen",
        "intro": (
            "Ob Handwerk, Logistik oder Gastronomie — wer im B2B neue Kunden gewinnen will, "
            "braucht passgenaue Firmenkontakte. Hier findest du Übersichten und Leitfäden "
            "für die wichtigsten Branchen in Deutschland."
        ),
        "categories": {
            "branchen_datenbank", "branchen_leads", "branche_special", "branchen_email",
            "branchen_google", "branchen_region", "branchen_stadt",
        },
    },
    "regionen": {
        "title": "Firmenadressen nach Region",
        "kicker": "Regionen",
        "intro": (
            "Deutschland ist föderal und branchenstark — deshalb zählt die Region. "
            "Bundesländer, Metropolen und Wirtschaftsräume im Überblick: "
            "wo du Firmen findest und wie du sie strukturiert ansprichst."
        ),
        "categories": {"region_datenbank", "region_leads", "stadt_datenbank", "stadt_leads", "branchen_region", "branchen_stadt"},
    },
    "loesungen": {
        "title": "Lösungen für B2B-Vertrieb & Marketing",
        "kicker": "Lösungen",
        "intro": (
            "Von der Firmensuche über qualifizierte Listen bis zur E-Mail-Sequenz — "
            "alles, was Teams brauchen, um in Deutschland planbar Neukunden zu gewinnen."
        ),
        "categories": {
            "datenbank", "email_marketing", "discover", "impressum", "sales",
            "ki", "platform", "import_export", "gruppen",
        },
    },
    "ratgeber": {
        "title": "Ratgeber Neukundengewinnung",
        "kicker": "Ratgeber",
        "intro": (
            "Praxisnahe Antworten für Geschäftsführung, Vertrieb und Marketing — "
            "wie du Firmen findest, bewertest und professionell ansprichst."
        ),
        "categories": {"intent", "combo"},
    },
}


def _hub_for_category(category: str) -> str:
    for hub_slug, meta in PUBLIC_HUBS.items():
        if category in meta["categories"]:
            return hub_slug
    return "loesungen"


SELECTION_QUOTAS: dict[str, int] = {
    "branchen_base": 150,
    "branchen_region": 100,
    "branchen_stadt": 70,
    "branchen_other": 35,
    "region": 55,
    "stadt": 55,
    "service": 50,
    "intent": 40,
    "combo": 40,
    "other": 15,
}


def _selection_bucket(row: KeywordRow) -> str:
    if row.category == "branche_special":
        return "branchen_other"
    if row.category in ("branchen_email", "branchen_google", "branchen_leads"):
        return "branchen_other"
    if row.category == "branchen_region":
        return "branchen_region"
    if row.category == "branchen_stadt":
        return "branchen_stadt"
    if row.category == "branchen_datenbank":
        return "branchen_base"
    if row.category in ("region_datenbank", "region_leads"):
        return "region"
    if row.category in ("stadt_datenbank", "stadt_leads"):
        return "stadt"
    if row.category == "intent":
        return "intent"
    if row.category == "combo":
        return "combo"
    if row.category in ("datenbank", "email_marketing", "discover", "impressum", "sales", "ki", "platform"):
        return "service"
    return "other"


def _content_input(row: KeywordRow) -> ContentInput:
    return ContentInput(
        keyword=row.keyword,
        slug=row.slug,
        category=row.category,
        page_type=row.page_type,
        industry=row.industry or "",
        region=row.region or "",
        city=row.city or "",
        service=row.service or "",
    )


def _add(rows: dict[str, KeywordRow], kw: KeywordRow) -> None:
    key = kw.keyword.lower().strip()
    if key not in rows or rows[key].priority < kw.priority:
        rows[key] = kw


def generate_keywords() -> list[KeywordRow]:
    rows: dict[str, KeywordRow] = {}
    industries = all_shop_industries()

    for cat, kw, prio in SERVICES:
        _add(rows, KeywordRow(kw, slugify(kw), cat, "service", prio, service=cat))
        for mod in SERVICE_MODIFIERS:
            phrase = f"{kw} {mod}"
            _add(rows, KeywordRow(phrase, slugify(phrase), cat, "service", prio - 5, service=cat))

    for phrase in HANDWERK_SPECIAL + LOGISTIK_SPECIAL + GASTRO_SPECIAL:
        cat = "branchen_datenbank"
        if "E-Mail" in phrase:
            cat = "branchen_email"
        _add(rows, KeywordRow(phrase, slugify(phrase), cat, "branche_special", 90))

    for industry in industries:
        for cat, tmpl, prio in INDUSTRY_TEMPLATES:
            kw = tmpl.format(industry=industry, region="", city="").strip()
            if "{region}" in tmpl or "{city}" in tmpl:
                continue
            _add(rows, KeywordRow(kw, slugify(kw), cat, "branche", prio, industry=industry))

        for bl in BUNDESLAENDER:
            for cat, tmpl, prio in INDUSTRY_TEMPLATES:
                if "{region}" not in tmpl:
                    continue
                kw = tmpl.format(industry=industry, region=bl, city="")
                _add(rows, KeywordRow(kw, slugify(kw), cat, "branche_region", prio, industry=industry, region=bl))

        for city in CITIES[:40]:
            for cat, tmpl, prio in INDUSTRY_TEMPLATES:
                if "{city}" not in tmpl:
                    continue
                kw = tmpl.format(industry=industry, region="", city=city)
                _add(rows, KeywordRow(kw, slugify(kw), cat, "branche_stadt", prio - 3, industry=industry, city=city))

        for cat, tmpl, prio in INTENT_TEMPLATES:
            kw = tmpl.format(industry=industry)
            _add(rows, KeywordRow(kw, slugify(kw), cat, "intent", prio, industry=industry))

    for bl in BUNDESLAENDER:
        for cat, tmpl, prio in REGION_TEMPLATES:
            kw = tmpl.format(region=bl)
            _add(rows, KeywordRow(kw, slugify(kw), cat, "region", prio, region=bl))

    for city in CITIES:
        for cat, tmpl, prio in CITY_TEMPLATES:
            kw = tmpl.format(city=city)
            _add(rows, KeywordRow(kw, slugify(kw), cat, "stadt", prio, city=city))

    # Kombinationen Service + Branche (Top-Industrien)
    top_ind = industries[:60]
    service_phrases = [s[1] for s in SERVICES[:20]]
    for ind in top_ind:
        for sp in service_phrases:
            kw = f"{sp} {ind}"
            _add(rows, KeywordRow(kw, slugify(kw), "combo", "combo", 70, industry=ind, service=sp))

    # DACH / Deutschland Varianten
    for kw_base in list(rows.values())[:800]:
        for suffix in [" Deutschland", " DE", " DACH"]:
            kw = kw_base.keyword + suffix
            if kw.lower() not in rows:
                _add(rows, KeywordRow(kw, slugify(kw), kw_base.category, kw_base.page_type, kw_base.priority - 8,
                                      industry=kw_base.industry, region=kw_base.region, city=kw_base.city))

    result = sorted(rows.values(), key=lambda r: (-r.priority, r.keyword))
    return result


def _page_content(row: KeywordRow) -> SeoPage:
    hub = _hub_for_category(row.category)
    editorial = build_editorial_content(_content_input(row))
    h1 = editorial["h1"]

    title = f"{h1} | LeadFactory"
    if len(title) > 62:
        title = f"{h1[:48]}… | LeadFactory"

    return SeoPage(
        slug=row.slug,
        keyword=row.keyword,
        title=title,
        h1=h1,
        meta_description=editorial["meta_description"],
        category=row.category,
        hub=hub,
        page_type=row.page_type,
        priority=row.priority,
        industry=row.industry or "",
        region=row.region or "",
        city=row.city or "",
        service=row.service or "",
        intro=editorial["intro"],
        sections=editorial["sections"],
        faq=editorial["faq"],
    )


def build_pages(keywords: list[KeywordRow], limit: int = 700) -> list[SeoPage]:
    pages: list[SeoPage] = []
    seen_h1: set[str] = set()
    seen_slugs: set[str] = set()
    bucket_counts: dict[str, int] = {k: 0 for k in SELECTION_QUOTAS}
    seen_industry_base: set[str] = set()
    seen_region_pair: set[tuple[str, str]] = set()
    seen_city_pair: set[tuple[str, str]] = set()

    def _try_add(row: KeywordRow) -> bool:
        if row.slug in seen_slugs:
            return False
        bucket = _selection_bucket(row)
        quota = SELECTION_QUOTAS.get(bucket, 10)
        if bucket_counts[bucket] >= quota:
            return False
        if bucket == "branchen_base" and row.industry:
            if row.industry in seen_industry_base:
                return False
        if bucket == "branchen_region" and row.industry and row.region:
            key = (row.industry, row.region)
            if key in seen_region_pair:
                return False
        if bucket == "branchen_stadt" and row.industry and row.city:
            key = (row.industry, row.city)
            if key in seen_city_pair:
                return False

        page = _page_content(row)
        if page.h1 in seen_h1:
            return False

        seen_slugs.add(row.slug)
        seen_h1.add(page.h1)
        bucket_counts[bucket] += 1
        if bucket == "branchen_base" and row.industry:
            seen_industry_base.add(row.industry)
        if bucket == "branchen_region" and row.industry and row.region:
            seen_region_pair.add((row.industry, row.region))
        if bucket == "branchen_stadt" and row.industry and row.city:
            seen_city_pair.add((row.industry, row.city))
        pages.append(page)
        return True

    # Pass 1: quota-basierte Auswahl (priorisiert)
    for row in keywords:
        _try_add(row)
        if len(pages) >= limit:
            break

    # Pass 2: bis 700 auffüllen — nur einzigartige H1, Quotas ignorieren
    if len(pages) < limit:
        for row in keywords:
            if len(pages) >= limit:
                break
            if row.slug in seen_slugs:
                continue
            page = _page_content(row)
            if page.h1 in seen_h1:
                continue
            seen_slugs.add(row.slug)
            seen_h1.add(page.h1)
            pages.append(page)

    by_hub: dict[str, list[SeoPage]] = {}
    for p in pages:
        by_hub.setdefault(p.hub, []).append(p)

    for p in pages:
        pool = [x for x in by_hub.get(p.hub, []) if x.slug != p.slug and x.h1 != p.h1]
        if p.industry:
            pool.sort(key=lambda x: (x.industry != p.industry, x.category != p.category, -x.priority))
        elif p.region:
            pool.sort(key=lambda x: (x.region != p.region, -x.priority))
        elif p.city:
            pool.sort(key=lambda x: (x.city != p.city, -x.priority))
        else:
            pool.sort(key=lambda x: (x.category == p.category, -x.priority))
        p.related = [{"slug": x.slug, "label": hub_article_title(_page_to_input(x))} for x in pool[:5]]
    return pages


def _page_to_input(page: SeoPage) -> ContentInput:
    return ContentInput(
        keyword=page.keyword,
        slug=page.slug,
        category=page.category,
        page_type=page.page_type,
        industry=page.industry,
        region=page.region,
        city=page.city,
        service=page.service,
    )


def _hub_card(page: SeoPage) -> dict:
    return hub_article_card(_page_to_input(page), page.intro, page.slug)


def _pick_hub_articles(
    pages: list[SeoPage],
    pred,
    max_n: int,
    seen: set[str] | None = None,
) -> tuple[list[dict], set[str]]:
    seen = seen or set()
    articles: list[dict] = []
    for p in sorted(pages, key=lambda x: -x.priority):
        if not pred(p):
            continue
        card = _hub_card(p)
        if card["title"] in seen:
            continue
        seen.add(card["title"])
        articles.append(card)
        if len(articles) >= max_n:
            break
    return articles, seen


def build_hub_manifest(pages: list[SeoPage]) -> dict:
    """Redaktionelle Hub-Struktur — Artikel-Karten statt Keyword-Listen."""

    def _featured(pool: list[SeoPage], n: int = 3) -> list[dict]:
        seen: set[str] = set()
        out: list[dict] = []
        for p in sorted(pool, key=lambda x: -x.priority):
            card = _hub_card(p)
            if card["title"] in seen:
                continue
            seen.add(card["title"])
            out.append(card)
            if len(out) >= n:
                break
        return out

    manifest: dict = {
        "overview": {
            "title": "Wissen für B2B in Deutschland",
            "intro": (
                "Guides, Brancheneinordnungen und Praxiswissen — "
                "geschrieben für Vertrieb, Marketing und Geschäftsführung."
            ),
            "hubs": [
                {"slug": "branchen", "title": "Branchen & Märkte", "desc": "Einordnung nach Wirtschaftszweigen"},
                {"slug": "regionen", "title": "Regionen & Standorte", "desc": "Metropolen und Bundesländer"},
                {"slug": "loesungen", "title": "Arbeitsweise & Tools", "desc": "Daten, Outreach, Vertrieb"},
                {"slug": "ratgeber", "title": "Guides & Methoden", "desc": "Neukundengewinnung in der Praxis"},
            ],
            "featured": _featured(pages, 4),
        },
    }

    pages_by_ind: dict[str, SeoPage] = {}
    for p in pages:
        if p.industry and p.industry not in pages_by_ind:
            pages_by_ind[p.industry] = p

    # Branchen: max. 2 Artikel pro Gruppe, mit Einleitungstext
    branchen_sections = []
    seen_branchen: set[str] = set()
    for group_name, industries in SHOP_INDUSTRY_GROUPS.items():
        articles: list[dict] = []
        for ind in industries:
            if ind not in pages_by_ind:
                continue
            card = _hub_card(pages_by_ind[ind])
            if card["title"] in seen_branchen:
                continue
            seen_branchen.add(card["title"])
            articles.append(card)
            if len(articles) >= 2:
                break
        if articles:
            branchen_sections.append({
                "title": group_name,
                "intro": BRANCHEN_GROUP_INTROS.get(group_name, ""),
                "articles": articles,
            })
    manifest["branchen"] = {
        "title": "Branchen & Märkte",
        "kicker": "Branchen",
        "intro": (
            "Jede Branche tickt anders — regional, saisonal, in der Ansprache. "
            "Hier findest du Einordnungen und Guides, keine Adresskataloge."
        ),
        "featured": _featured([p for p in pages if p.hub == "branchen"], 3),
        "sections": branchen_sections[:8],
    }

    # Regionen: Metropolen als Feature, Bundesländer mit je 1 Artikel
    region_sections = []
    seen_region: set[str] = set()
    top_cities = ["Berlin", "Hamburg", "München", "Köln", "Frankfurt am Main", "Stuttgart", "Düsseldorf"]
    metro, seen_region = _pick_hub_articles(
        pages, lambda p: p.city in top_cities and not p.industry, 4, seen_region,
    )
    if metro:
        region_sections.append({
            "title": "Metropolen",
            "intro": "Großstädte konzentrieren Konzerne, Mittelstand und Dienstleister — jede Metropole hat eigene Schwerpunkte.",
            "articles": metro,
        })
    for bl in BUNDESLAENDER:
        articles, seen_region = _pick_hub_articles(pages, lambda p, bl=bl: p.region == bl, 1, seen_region)
        if articles:
            region_sections.append({
                "title": bl,
                "intro": f"Regionaler B2B-Vertrieb in {bl} — Strukturen, Cluster und Erreichbarkeit.",
                "articles": articles,
            })
    manifest["regionen"] = {
        "title": "Regionen & Standorte",
        "kicker": "Regionen",
        "intro": (
            "Deutschland ist föderal und branchenstark. "
            "Wer regional verkauft, braucht lokales Verständnis — nicht nur PLZ-Filter."
        ),
        "featured": _featured([p for p in pages if p.hub == "regionen"], 3),
        "sections": region_sections[:10],
    }

    # Lösungen: 4 Säulen, je 1–2 Artikel + Fließtext
    loesung_groups = [
        ("Datenbank & Adressen", lambda p: p.category in {"datenbank", "import_export", "gruppen"}),
        ("E-Mail & Outreach", lambda p: p.category == "email_marketing"),
        ("Discover & Recherche", lambda p: p.category in {"discover", "impressum"}),
        ("Vertrieb & Automatisierung", lambda p: p.category in {"sales", "ki", "platform"}),
    ]
    loesung_sections = []
    seen_loesung: set[str] = set()
    for title, pred in loesung_groups:
        articles, seen_loesung = _pick_hub_articles(pages, pred, 2, seen_loesung)
        if articles:
            loesung_sections.append({
                "title": title,
                "intro": LOESUNG_PILLAR_INTROS.get(title, ""),
                "articles": articles,
            })
    manifest["loesungen"] = {
        "title": "Arbeitsweise & Tools",
        "kicker": "Lösungen",
        "intro": (
            "Von der Firmensuche bis zur Sequenz — wie Teams in Deutschland "
            "planbar Neukunden gewinnen, ohne Tool-Chaos."
        ),
        "featured": _featured([p for p in pages if p.hub == "loesungen"], 3),
        "sections": loesung_sections,
    }

    # Ratgeber: thematische Blöcke, je 2–3 Artikel
    ratgeber_pages = [p for p in pages if p.hub == "ratgeber"]
    intent_articles, _ = _pick_hub_articles(ratgeber_pages, lambda p: p.category == "intent", 4, set())
    combo_articles, _ = _pick_hub_articles(ratgeber_pages, lambda p: p.category == "combo", 4, set())
    ratgeber_sections = []
    if intent_articles:
        ratgeber_sections.append({
            "title": "Methoden & Einstieg",
            "intro": "Wie du Zielgruppen findest, priorisierst und professionell ansprichst.",
            "articles": intent_articles,
        })
    if combo_articles:
        ratgeber_sections.append({
            "title": "Branche trifft Kanal",
            "intro": "Konkrete Kombinationen aus Branche, Tool und Vorgehen — für den Alltag im Vertrieb.",
            "articles": combo_articles,
        })
    manifest["ratgeber"] = {
        "title": "Guides & Methoden",
        "kicker": "Ratgeber",
        "intro": (
            "Praxisnahe Texte für Geschäftsführung, Vertrieb und Marketing — "
            "ohne Buzzwords, mit klarem Fokus auf Umsetzung."
        ),
        "featured": _featured(ratgeber_pages, 3),
        "sections": ratgeber_sections,
    }

    return manifest


def write_sitemap(pages: list[SeoPage], path: Path) -> None:
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for hub in ("wissen", "wissen/branchen", "wissen/regionen", "wissen/loesungen", "wissen/ratgeber"):
        lines.append(f"  <url><loc>{BASE_URL}/{hub}</loc><changefreq>weekly</changefreq><priority>0.8</priority></url>")
    for p in pages:
        lines.append(f"  <url><loc>{BASE_URL}/leads/{p.slug}</loc><changefreq>monthly</changefreq><priority>0.7</priority></url>")
    lines.append("</urlset>")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    DOCS_SEO.mkdir(parents=True, exist_ok=True)
    PUBLIC_SEO.mkdir(parents=True, exist_ok=True)
    GENERATED.mkdir(parents=True, exist_ok=True)

    keywords = generate_keywords()
    print(f"Generated {len(keywords)} unique keywords")

    # Interne Keyword-Listen (nicht öffentlich verlinkt)
    csv_path = DOCS_SEO / "keywords.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["keyword", "slug", "category", "page_type", "priority", "industry", "region", "city", "service"])
        w.writeheader()
        for row in keywords:
            w.writerow(asdict(row))

    top5000 = keywords[:5000]
    with (DOCS_SEO / "keywords-top5000.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["keyword", "slug", "category", "page_type", "priority", "industry", "region", "city", "service"])
        w.writeheader()
        for row in top5000:
            w.writerow(asdict(row))

    pages = build_pages(keywords, 700)
    pages_json = json.dumps([asdict(p) for p in pages], ensure_ascii=False)
    (PUBLIC_SEO / "pages-top700.json").write_text(pages_json, encoding="utf-8")

    hubs = build_hub_manifest(pages)
    (PUBLIC_SEO / "hubs.json").write_text(json.dumps(hubs, ensure_ascii=False, indent=2), encoding="utf-8")

    write_sitemap(pages, PUBLIC_SEO / "sitemap-leads.xml")

    print(f"Wrote {csv_path} (internal)")
    print(f"Wrote pages-top700.json ({len(pages)} pages)")
    print(f"Wrote hubs.json ({len(hubs) - 1} category hubs)")


if __name__ == "__main__":
    main()
