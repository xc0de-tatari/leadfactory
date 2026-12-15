"""Branchenliste für den Datenbank-Shop — gruppiert wie Listflix/AdressMonster."""

from __future__ import annotations

SHOP_INDUSTRY_GROUPS: dict[str, list[str]] = {
    "Handwerk & Bau": [
        "Handwerk",
        "Elektriker",
        "Installateur",
        "Sanitär",
        "Heizung",
        "Klima",
        "Maler",
        "Trockenbau",
        "Fliesenleger",
        "Dachdecker",
        "Zimmerer",
        "Schreiner",
        "Tischler",
        "Metallbau",
        "Schlosser",
        "Schweißer",
        "Bauunternehmen",
        "Generalunternehmer",
        "Tiefbau",
        "Hochbau",
        "Maurer",
        "Betonbau",
        "Abbruch",
        "Gerüstbau",
        "Asphaltbau",
        "Pflasterbau",
        "GaLaBau",
        "Gartenbau",
        "Landschaftsbau",
        "Hausmeister",
        "Gebäudereinigung",
        "Fensterbau",
        "Glaser",
        "Rolladenbau",
        "Sicherheitstechnik",
        "Alarmanlagen",
        "Brandschutz",
        # Google-Places-Typen (job_runner._types_to_industry)
        "Bau & Handwerk",
        "Software & IT",
    ],
    "IT & Digital": [
        "Software",
        "Softwareentwicklung",
        "IT-Dienstleister",
        "IT-Systemhaus",
        "EDV",
        "Webagentur",
        "Digitalagentur",
        "App-Entwicklung",
        "SaaS",
        "Cloud",
        "Cybersecurity",
        "Datenschutz",
        "Hosting",
        "Rechenzentrum",
        "Telekommunikation",
        "Netzwerktechnik",
        "ERP-Beratung",
        "CRM-Beratung",
        "E-Commerce Agentur",
        "SEO Agentur",
        "Performance Marketing",
        "Social Media Agentur",
        "UX Design",
        "Game Development",
        "KI & Machine Learning",
        "Automatisierung",
    ],
    "Marketing & Medien": [
        "Marketing",
        "Werbeagentur",
        "Marketingagentur",
        "PR Agentur",
        "Designagentur",
        "Grafikdesign",
        "Druckerei",
        "Copywriting",
        "Content Marketing",
        "Influencer Marketing",
        "Eventagentur",
        "Messebau",
        "Foto & Video",
        "Filmproduktion",
        "Podcast Produktion",
        "Medienproduktion",
        "Verlag",
        "Rundfunk",
    ],
    "Beratung & Recht": [
        "Unternehmensberatung",
        "Managementberatung",
        "Steuerberater",
        "Wirtschaftsprüfer",
        "Rechtsanwalt",
        "Notar",
        "Patentanwalt",
        "Insolvenzberatung",
        "Personalberatung",
        "Headhunter",
        "Interim Management",
        "Coaching",
        "Business Coaching",
        "HR Beratung",
        "Compliance Beratung",
    ],
    "Finanz & Versicherung": [
        "Bank",
        "Finanzdienstleister",
        "Versicherung",
        "Versicherungsmakler",
        "Finanzberater",
        "Factoring",
        "Leasing",
        "Private Equity",
        "Venture Capital",
        "Immobilienfinanzierung",
    ],
    "Gesundheit & Pflege": [
        "Arzt",
        "Zahnarzt",
        "Klinik",
        "Praxis",
        "Physiotherapie",
        "Ergotherapie",
        "Logopädie",
        "Apotheke",
        "Medizintechnik",
        "Pflegedienst",
        "Altenpflege",
        "Ambulanter Pflegedienst",
        "Seniorenheim",
        "Wellness",
        "Fitnessstudio",
        "Heilpraktiker",
        "Psychotherapie",
        "Optiker",
        "Hörgeräteakustiker",
    ],
    "Industrie & Produktion": [
        "Produktion",
        "Fertigung",
        "Maschinenbau",
        "Anlagenbau",
        "Automotive",
        "Automobilzulieferer",
        "Elektrotechnik",
        "Feinmechanik",
        "Kunststofftechnik",
        "Chemie",
        "Pharma",
        "Lebensmittelproduktion",
        "Getränkeindustrie",
        "Textilindustrie",
        "Möbelindustrie",
        "Verpackung",
        "Logistik",
        "Spedition",
        "Transport",
        "Kurier",
        "Lagerlogistik",
        "Fulfillment",
    ],
    "Handel & Gastronomie": [
        "Einzelhandel",
        "Großhandel",
        "E-Commerce",
        "Online-Shop",
        "Autohaus",
        "Kfz-Werkstatt",
        "Restaurant",
        "Gastronomie",
        "Hotel",
        "Catering",
        "Bäckerei",
        "Metzgerei",
        "Supermarkt",
        "Getränkemarkt",
        "Baumarkt",
        "Möbelhandel",
        "Modehandel",
        "Optik Fachhandel",
        "Blumenhandel",
    ],
    "Immobilien": [
        "Immobilien",
        "Immobilienmakler",
        "Hausverwaltung",
        "Bauträger",
        "Projektentwicklung",
        "Facility Management",
        "Architekt",
        "Ingenieurbüro",
        "Statik",
        "Immobilieninvestment",
    ],
    "Bildung & Soziales": [
        "Schule",
        "Kita",
        "Universität",
        "Weiterbildung",
        "Sprachschule",
        "Nachhilfe",
        "Fahrschule",
        "Soziale Einrichtung",
        "Caritas",
        "Diakonie",
        "Verein",
        "Stiftung",
    ],
    "Sonstige Dienstleistungen": [
        "Reinigung",
        "Sicherheitsdienst",
        "Detektei",
        "Umzug",
        "Entsorgung",
        "Recycling",
        "Schädlingsbekämpfung",
        "Schornsteinfeger",
        "Kaminbau",
        "Bestattung",
        "Hochzeitsplaner",
        "Reisebüro",
        "Tierarzt",
        "Hundeschule",
        "Kosmetik",
        "Friseur",
        "Tattoo Studio",
        "Autovermietung",
        "Tankstelle",
        "Werkzeugverleih",
    ],
}


def all_shop_industries() -> list[str]:
    seen: set[str] = set()
    flat: list[str] = []
    for items in SHOP_INDUSTRY_GROUPS.values():
        for name in items:
            key = name.lower()
            if key not in seen:
                seen.add(key)
                flat.append(name)
    return sorted(flat, key=str.lower)


def shop_industry_groups_public() -> list[dict]:
    return [{"category": cat, "industries": items} for cat, items in SHOP_INDUSTRY_GROUPS.items()]


SHOP_INDUSTRY_ALIASES: dict[str, str] = {
    "Bau": "Bauunternehmen",
}

# Shop-Labels → tatsächliche Lead.industry-Werte im Katalog (demo-shop: überwiegend „Transport“)
LOGISTICS_SHOP_LABELS = frozenset(
    {
        "Logistik",
        "Spedition",
        "Transport",
        "Kurier",
        "Lagerlogistik",
        "Fulfillment",
        "Umzug",
    }
)

CATALOG_DB_INDUSTRY_VALUES: list[str] = [
    "Transport",
    "transporte",
    "Luftfracht",
    "Shipping Service",
    "Moving Company",
    "Courier Service",
    "Transportation Service",
]


def shop_db_industry_values(industry: str) -> list[str] | None:
    """Exakte DB-Branchen für Shop-Auswahl (wenn Katalog andere Labels nutzt)."""
    raw = (industry or "").strip()
    if not raw:
        return None
    key = SHOP_INDUSTRY_ALIASES.get(raw, raw)
    if raw in LOGISTICS_SHOP_LABELS or key in LOGISTICS_SHOP_LABELS:
        return list(CATALOG_DB_INDUSTRY_VALUES)
    return None


SHOP_INDUSTRY_UMBRELLAS = frozenset({"Handwerk", "Bau"})


def is_logistics_shop_industry(industry: str) -> bool:
    return shop_db_industry_values(industry) is not None


def shop_exclude_industries_for_selection(industry: str) -> list[str]:
    """Nicht-Logistik-Branchen dürfen keine Transport-Leads als Treffer zählen."""
    excluded = ["test"]
    if not is_logistics_shop_industry(industry):
        excluded.extend(CATALOG_DB_INDUSTRY_VALUES)
    return excluded


def shop_industry_match_terms(industry: str) -> list[str]:
    """Exakte Branche — Gruppe nur bei Oberbegriffen Handwerk/Bau; Logistik inkl. Transport."""
    raw = (industry or "").strip()
    if not raw:
        return []
    key = SHOP_INDUSTRY_ALIASES.get(raw, raw)
    if raw in LOGISTICS_SHOP_LABELS or key in LOGISTICS_SHOP_LABELS:
        return sorted(LOGISTICS_SHOP_LABELS)
    expand_group = raw in SHOP_INDUSTRY_UMBRELLAS
    for items in SHOP_INDUSTRY_GROUPS.values():
        if key in items:
            return items if expand_group else [key]
    return [key]
