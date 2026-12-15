"""Editorial page content — unique H1, Intro, Sections, FAQ per keyword intent."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

# Minimal row interface (KeywordRow fields used here)
@dataclass
class ContentInput:
    keyword: str
    slug: str
    category: str
    page_type: str
    industry: str = ""
    region: str = ""
    city: str = ""
    service: str = ""


def _kw(row: ContentInput) -> str:
    return row.keyword.lower()


def _loc(row: ContentInput) -> str:
    return row.city or row.region or "Deutschland"


def _title_phrase(text: str) -> str:
    """Natural headline from keyword — not raw keyword dump."""
    t = text.strip()
    if not t:
        return "B2B in Deutschland"
    return t[0].upper() + t[1:]


def _angle(row: ContentInput) -> str:
    k = _kw(row)
    if any(x in k for x in ("alternative", "vergleich")):
        return "compare"
    if any(x in k for x in ("preis", "kosten")):
        return "pricing"
    if any(x in k for x in ("excel", "csv", "download")):
        return "export"
    if any(x in k for x in ("software", "tool", "plattform")):
        return "software"
    if any(x in k for x in ("agentur", "service", "anbieter")):
        return "agency"
    if "cold email" in k or "cold-email" in row.slug:
        return "cold_email"
    if any(x in k for x in ("sequenz", "outreach", "newsletter")):
        return "outreach"
    if "google" in k or "maps" in k or "places" in k:
        return "google"
    if "impressum" in k:
        return "impressum"
    if row.category == "intent":
        return "guide"
    if row.category == "combo":
        return "combo"
    if row.region or row.city:
        return "regional"
    if row.industry:
        return "industry"
    return row.category or "general"


def editorial_h1(row: ContentInput) -> str:
    k = _kw(row)
    ind = row.industry
    loc = _loc(row)

    if ind and row.city:
        if "leads" in k or "kaltakquise" in k:
            return f"{ind} in {row.city}: Leads für Telefonakquise"
        if "adress" in k:
            return f"Firmenadressen {ind} in {row.city}"
        return f"{ind}-Unternehmen in {row.city} — B2B-Kontakte"

    if ind and row.region:
        if "adress" in k:
            return f"Adressliste {ind} in {row.region}"
        if "leads" in k:
            return f"B2B-Leads {ind} in {row.region}"
        return f"{ind} in {row.region} — Firmen für den Vertrieb"

    if ind and row.category.startswith("branchen"):
        if "excel" in k:
            return f"Firmenliste {ind} als Excel — Sofort-Download"
        if "e-mail" in k or "email" in k:
            return f"E-Mail-Liste {ind} — B2B-Outreach vorbereiten"
        if "kontaktliste" in k:
            return f"Kontaktliste {ind} — Telefon & E-Mail"
        if "leads kaufen" in k or "leads" in k and "kaufen" in k:
            return f"{ind}-Leads kaufen — qualifizierte Firmenkontakte"
        if "b2b leads" in k:
            return f"B2B-Leads {ind} — für Outbound & Pipeline"
        if "firmendatenbank" in k or "datenbank" in k:
            return f"Firmendatenbank {ind} — filterbar & exportierbar"
        if "adress" in k:
            return f"Firmenadressen {ind} — regional eingrenzen"
        if "google" in k:
            return f"Google-Leads {ind} — über Discover finden"
        if "neukundengewinnung" in k:
            return f"Neukundengewinnung {ind} — strukturiert starten"
        if "kaltakquise" in k:
            return f"Kaltakquise {ind} — Liste & Gesprächseinstieg"
        if "firmen finden" in k:
            return f"{ind}-Firmen finden — Recherche ohne Umwege"
        if "firmenliste" in k and "kaufen" in k:
            return f"Firmenliste {ind} kaufen — mit Live-Vorschau"
        return f"Firmenkontakte {ind} — Vertrieb & Marketing"

    if row.category == "datenbank" or row.service == "datenbank":
        if "excel" in k:
            return "Firmenlisten als Excel — B2B-Export in Minuten"
        if "csv" in k:
            return "B2B-Adressen als CSV — für CRM und Kampagnen"
        if "kaufen" in k and "agentur" in k:
            return "Firmenadressen für Agenturen — skalierbar beschaffen"
        if "kaufen" in k and "alternative" in k:
            return "Firmenadressen-Anbieter — worauf B2B-Teams achten"
        if "kaufen" in k and "anbieter" in k:
            return "B2B-Adressanbieter — Qualität statt Masse"
        if "kaufen" in k and "vergleich" in k:
            return "Firmenadressen im Vergleich — Kriterien für Entscheider"
        if "kaufen" in k:
            return "Firmenadressen online kaufen — Vorschau vor dem Download"
        if "firmendatenbank" in k:
            return "Firmendatenbank Deutschland — Branche, Region, Umfang"
        if "b2b datenbank" in k:
            return "B2B-Datenbank aufbauen — ohne manuelle Recherche"
        if "adressliste" in k:
            return "Adresslisten B2B — konfigurierbar im Shop"
        if "download" in k or "sofort" in k:
            return "Firmendaten sofort downloaden — nach Zahlung bereit"
        if "preis" in k or "kosten" in k:
            return "Preise für B2B-Firmenadressen — transparent kalkuliert"
        if "service" in k:
            return "Datenbank-Service B2B — Listen on demand"
        return _title_phrase(row.keyword)

    if row.category == "email_marketing" or row.service == "email_marketing":
        if "cold email" in k:
            return "Cold E-Mail B2B — seriös, personalisiert, skalierbar"
        if "outreach" in k:
            return "B2B-Outreach per E-Mail — von der Liste zur Sequenz"
        if "sequenz" in k:
            return "E-Mail-Sequenzen im B2B — Follow-ups automatisiert"
        if "newsletter" in k:
            return "B2B-Newsletter & Lead-Listen — Zielgruppe zuerst"
        if "service" in k:
            return "E-Mail-Marketing-Service B2B — Kampagnen aus einer Hand"
        if "software" in k or "tool" in k:
            return "E-Mail-Marketing-Software B2B — integriert mit Leads"
        if "agentur" in k:
            return "E-Mail-Marketing für Agenturen — Multi-Kunden-fähig"
        if "b2b e-mail" in k or "e-mail marketing b2b" in k:
            return "E-Mail Marketing B2B — Zielgruppe, Sequenz, Antwort"
        return _title_phrase(row.keyword)

    if row.category == "discover" or row.service == "discover":
        if "maps" in k:
            return "Firmen über Google Maps finden — Discover für B2B"
        if "places" in k:
            return "Google Places Leads — regional durchsuchbar"
        if "generation" in k:
            return "Lead Generation über Google — systematisch statt zufällig"
        if "firmen finden" in k:
            return "Firmen auf Google Business finden — mit Anreicherung"
        return "Google Business Leads — suchen, anreichern, kontaktieren"

    if row.category == "impressum":
        if "scraper" in k:
            return "Impressum-Daten für B2B — strukturiert statt manuell"
        return "Impressum-Kontakte B2B — Geschäftsführung & E-Mail"

    if row.category == "sales":
        if "pipeline" in k:
            return "B2B-Pipeline — Stages, Historie, Abschlussquote"
        if "lead management" in k:
            return "Lead Management B2B — vom Erstkontakt zum Deal"
        return "B2B-Vertriebssoftware — Sales Hub für Teams"

    if row.category == "ki":
        if "agent" in k:
            return "KI-Agent im Vertrieb — Routine delegieren"
        if "automatisierung" in k:
            return "Vertriebsautomatisierung B2B — weniger Klicks, mehr Gespräche"
        return "KI in der Lead-Generierung — schneller zur shortlist"

    if row.category == "platform":
        k = _kw(row)
        if "software" in k and "deutschland" in k:
            return "Lead-Generation-Software für Deutschland — integriert & skalierbar"
        if "agentur" in k:
            return "Lead-Software für Agenturen — Multi-Kunden-fähig"
        if "alternative" in k:
            return "Alternativen zur Lead-Software — worauf es im B2B ankommt"
        if "vergleich" in k:
            return "Lead-Tools im Vergleich — Daten, Prozess, Preis"
        if "b2b lead software" in k:
            return "B2B Lead Software — vom Erstkontakt zur Sequenz"
        if "neukundengewinnung" in k:
            return "Neukundengewinnung B2B — Plattform statt Tool-Salat"
        if "direktmarketing" in k:
            return "Direktmarketing B2B — datenbasiert und messbar"
        if "revenue" in k:
            return "B2B Revenue Engine — Leads, Vertrieb, Outreach vereint"
        return _title_phrase(row.keyword)

    if row.region and not ind:
        if "neukundengewinnung" in k:
            return f"Neukundengewinnung B2B in {row.region}"
        if "vertrieb" in k:
            return f"B2B-Vertrieb in {row.region} — Firmen gezielt ansprechen"
        if "excel" in k:
            return f"Firmenliste {row.region} als Excel"
        return f"B2B-Firmenadressen in {row.region}"

    if row.city and not ind:
        if "kaufen" in k:
            return f"Firmenliste {row.city} — Adressen für B2B-Kampagnen"
        if "neukundengewinnung" in k:
            return f"Neukundengewinnung in {row.city}"
        return f"B2B-Kontakte in {row.city}"

    if row.category == "intent" and ind:
        if "kaltakquise" in k:
            return f"Kaltakquise {ind} — Tipps für den ersten Anruf"
        if "kunden" in k and "finde" in k:
            return f"Neue Kunden in der Branche {ind} finden"
        if "generieren" in k:
            return f"B2B-Leads {ind} generieren — Schritt für Schritt"
        return f"{ind}-Firmen finden — für Vertrieb & Marketing"

    if row.category == "combo" and ind:
        return f"{_title_phrase(row.keyword)} — Praxis für {ind}"

    return _title_phrase(row.keyword)


def _city_sections(city: str) -> list[dict[str, str]]:
    return [
        {"title": f"Unternehmenslandschaft {city}", "body": (
            f"{city} bündelt Konzernstandorte, Mittelstand und Dienstleister — "
            f"ein heterogenes Umfeld für B2B-Vertrieb. Wer pauschal deutschlandweit "
            f"sucht, verfehlt oft lokale Entscheider und regionale Besonderheiten."
        )},
        {"title": "Listen nach Branche & Qualität", "body": (
            f"Im Datenbank-Shop grenzt du auf {city} und passende Branchen ein. "
            f"Vorschau vor dem Kauf, CSV nach Zahlung — für Telefonakquise, "
            f"Post oder als Sequenz-Basis."
        )},
        {"title": "Discover vor Ort", "body": (
            f"Discover durchsucht Google Business gezielt in {city} — "
            f"inklusive Impressum-Anreicherung für E-Mail und Ansprechpartner."
        )},
        {"title": "Vertrieb mit Kontext", "body": (
            f"Lokaler Bezug im Erstkontakt erhöht die Erreichbarkeit. Sales Hub "
            f"dokumentiert Gespräche pro Firma — Marketing und Vertrieb bleiben synchron."
        )},
    ]


def _region_sections(region: str) -> list[dict[str, str]]:
    return [
        {"title": f"B2B-Markt in {region}", "body": (
            f"{region} hat eigene Branchenschwerpunkte und Wirtschaftsstruktur. "
            f"Generische Deutschland-Listen ohne Regionalfilter erzeugen Streuverluste "
            f"im Vertrieb — besonders bei persönlicher Ansprache."
        )},
        {"title": "Regionale Firmenlisten", "body": (
            f"Bundesland-Filter auf {region}, optional Stadt und Branche. "
            f"Konfigurator mit Live-Vorschau — du bestellst nur, was verfügbar ist."
        )},
        {"title": "Discover & Anreicherung", "body": (
            f"Ergänze Shop-Listen mit Discover-Läufen für {region}: Google Business, "
            f"Impressum, Register — strukturiert statt manuell recherchiert."
        )},
        {"title": "Vom Kontakt zum Abschluss", "body": (
            "Pipeline, Anrufnotizen und E-Mail-Sequenzen im gleichen Workspace — "
            "ohne Export in externe Tools."
        )},
    ]


def _combo_sections(ind: str, keyword: str) -> list[dict[str, str]]:
    focus = keyword.split(ind)[0].strip() or keyword
    return [
        {"title": f"Use Case: {ind}", "body": (
            f"Teams, die {focus} für {ind} einsetzen, brauchen passende Firmenkontakte "
            f"und einen wiederholbaren Ablauf — nicht nur eine Adressdatei ohne Kontext."
        )},
        {"title": "Zielgruppe definieren", "body": (
            f"Größe, Region und Technologie eingrenzen — dann Discover oder Shop-Liste "
            f"für {ind}. Qualifizierung im Sales Hub vor dem ersten Outreach."
        )},
        {"title": "Umsetzung in LeadFactory", "body": (
            f"Listen, Sequenzen und Pipeline für {ind} in einem System — "
            f"weniger Handoffs zwischen Recherche, Vertrieb und Marketing."
        )},
        {"title": "Skalierung", "body": (
            f"Erfolgreiche Ansätze lassen sich auf andere Regionen oder Sub-Segmente "
            f"in {ind} übertragen — mit dokumentierten Vorlagen und KI-Assistenz."
        )},
    ]


def _sections_for(row: ContentInput, angle: str, h1: str) -> list[dict[str, str]]:
    ind = row.industry
    loc = _loc(row)

    if row.category == "combo" and ind:
        return _combo_sections(ind, row.keyword)
    if row.city and not ind and row.category.startswith("stadt"):
        return _city_sections(row.city)
    if row.region and not ind and row.category.startswith("region"):
        return _region_sections(row.region)
    if ind and row.region and row.category == "branchen_region":
        return [
            {"title": f"{ind} in {row.region}", "body": (
                f"Die Kombination {ind} und {row.region} erfordert präzise Filter — "
                f"nicht jede Deutschland-Liste trifft lokale Anbieter und Entscheider."
            )},
            {"title": "Regionale Firmenliste", "body": (
                f"Im Shop: Branche {ind}, Bundesland {row.region}, Qualitätsstufe wählen. "
                f"Vorschau zeigt verfügbaren Umfang vor dem Kauf."
            )},
            {"title": "Discover ergänzen", "body": (
                f"Discover findet {ind}-Betriebe in {row.region} über Google Business — "
                f"Impressum liefert Ansprechpartner und E-Mail."
            )},
            {"title": "Vertrieb vor Ort", "body": (
                f"Regionaler Bezug im Erstkontakt — Sales Hub dokumentiert Anrufe "
                f"und Follow-ups pro Firma."
            )},
        ]
    if ind and row.city and row.category == "branchen_stadt":
        return [
            {"title": f"{ind} in {row.city}", "body": (
                f"{row.city} konzentriert {ind}-Anbieter und Nachfrager — "
                f"eine stadtscharfe Liste erhöht die Relevanz im Vertrieb."
            )},
            {"title": "Liste konfigurieren", "body": (
                f"Branche {ind}, Stadt {row.city}, Stückzahl und Qualität — "
                f"Live-Vorschau im Datenbank-Shop."
            )},
            {"title": "Anreicherung", "body": (
                "Impressum und Google Business ergänzen Telefon, E-Mail und "
                "Geschäftsführung — aus öffentlichen Quellen."
            )},
            {"title": "Outreach", "body": (
                "Telefonakquise oder E-Mail-Sequenz — direkt aus dem Workspace, "
                "ohne manuellen Export."
            )},
        ]
    if row.category == "branchen_email" and ind:
        return [
            {"title": f"Zielgruppe {ind}", "body": (
                f"E-Mail-Kampagnen an {ind}-Unternehmen brauchen erreichbare "
                f"Geschäftskontakte — nicht info@-Postfächer ohne Ansprechpartner."
            )},
            {"title": "Listen & Sequenzen", "body": (
                f"Shop-Liste oder Discover für {ind}, dann mehrstufige Sequenz "
                f"mit Absender-Rotation und Versandfenster."
            )},
            {"title": "Antworten managen", "body": (
                "Positive Replies gehen in den Sales Hub — Vertrieb übernimmt "
                " ohne E-Mail-Forward-Chaos."
            )},
            {"title": "Compliance", "body": (
                "B2B-Ansprache mit Impressum-Bezug — dokumentierte Opt-outs "
                " und nachvollziehbare Kampagnenhistorie."
            )},
        ]

    profiles: dict[str, list[dict[str, str]]] = {
        "export": [
            {"title": "Export-Formate & Felder", "body": (
                "CSV und Excel mit konsistenten Spalten: Firma, Adresse, Branche, Telefon, "
                "E-Mail, Webseite, Ansprechpartner. Direkt in CRM, Dialer oder Mail-Tool importierbar — "
                "ohne Nachbearbeitung in Tabellenkalkulationen."
            )},
            {"title": "Shop-Konfigurator", "body": (
                f"Branche, Region und Stückzahl wählen{f', z. B. {ind}' if ind else ''} — "
                "Live-Vorschau zeigt Umfang und Datenqualität. Nach Zahlung steht der Download "
                "sofort bereit, inklusive E-Mail mit Link."
            )},
            {"title": "Qualitätsstufen", "body": (
                "Standard, Premium oder Maximum: je nach Bedarf mit Impressum-Anreicherung, "
                "Registerdaten und validierten Kontaktdaten. Du zahlst nur für den Umfang, "
                "den dein Use Case braucht."
            )},
            {"title": "Weiterverarbeitung", "body": (
                "Listen lassen sich im Workspace fortführen: Discover ergänzt Lücken, "
                "Sales Hub dokumentiert Anrufe, Sequenzen starten Outreach — ohne erneuten Export."
            )},
        ],
        "compare": [
            {"title": "Worauf Entscheider achten", "body": (
                "Aktualität, Quellenqualität, Filtertiefe, Rechtsgrundlage und Support. "
                "Billige Massenlisten verlieren gegen gezielte Daten mit Anreicherung — "
                "messbar in Rücklaufquote und Terminrate."
            )},
            {"title": "LeadFactory im Kontext", "body": (
                "Nicht nur Adressen: Discover, Impressum, Pipeline und E-Mail in einem System. "
                "Wer heute nur eine CSV kauft, kann morgen denselben Workspace für laufende "
                "Neukundengewinnung nutzen."
            )},
            {"title": "Transparenz vor dem Kauf", "body": (
                "Konfigurator mit Vorschau — du siehst, was du bekommst. Keine versteckten "
                "Pakete, klare Preislogik nach Menge und Qualitätsstufe."
            )},
            {"title": "Für Agenturen & Teams", "body": (
                "Multi-Projekt-fähig: verschiedene Branchen und Regionen parallel, "
                "einheitliche Datenqualität für Kundenprojekte und interne Kampagnen."
            )},
        ],
        "pricing": [
            {"title": "Preislogik", "body": (
                "Abhängig von Anzahl und Qualitätsstufe — skaliert mit Volumen. "
                "Im Konfigurator siehst du den Endpreis, bevor du bestellst."
            )},
            {"title": "Einzelkauf vs. Plan", "body": (
                "Einmalige Liste im Shop für Projekte mit klarem Bedarf. Monatsplan für Teams, "
                "die laufend suchen, anrufen und sequenzen — inklusive Discover-Läufe und Credits."
            )},
            {"title": "ROI im B2B", "body": (
                "Ein qualifizierter Termin rechtfertigt oft schon eine kleine Liste. "
                "Entscheidend ist nicht der Listenpreis, sondern Trefferquote und Prozessgeschwindigkeit."
            )},
            {"title": "Keine Überraschungen", "body": (
                "Kein verstecktes Abo beim Shop-Kauf. Pläne monatlich kündbar — "
                "Enterprise-Optionen für Agenturen mit höherem Volumen."
            )},
        ],
        "cold_email": [
            {"title": "Zielgruppe zuerst", "body": (
                "Cold E-Mail funktioniert mit präziser Liste und relevantem Anlass — "
                "nicht mit generischen Fließtexten. Discover und Shop liefern die Basis."
            )},
            {"title": "Sequenzen & Absender", "body": (
                "Mehrstufige Sequenzen, Rotation mehrerer Absender, Versandfenster nach deutscher "
                "Geschäftszeit. Antworten landen im gleichen Hub wie deine Leads."
            )},
            {"title": "Compliance im B2B", "body": (
                "Geschäftliche Ansprache, Impressum-Pflichten, dokumentierte Opt-out-Prozesse. "
                "LeadFactory ist auf den deutschen B2B-Markt ausgelegt — nicht auf Spam-Volumen."
            )},
            {"title": "Messbarkeit", "body": (
                "Öffnungen, Antworten, Termine — pro Kampagne und Absender nachvollziehbar. "
                "So optimierst du Betreffzeilen und Follow-ups datenbasiert."
            )},
        ],
        "google": [
            {"title": "Discover-Suche", "body": (
                f"Google Business nach Branche und Standort durchsuchen{f' — z. B. {ind} in {loc}' if ind else ''}. "
                "Deep Search mit Synonymen findet deutlich mehr Betriebe als manuelle Maps-Recherche."
            )},
            {"title": "Impressum-Anreicherung", "body": (
                "E-Mail, Telefon, Geschäftsführung, Register — aus Impressum und öffentlichen Quellen. "
                "Aus Maps-Einträgen werden anrufbare Kontakte."
            )},
            {"title": "Lead Intelligence", "body": (
                "Bewertung und Priorisierung nach Vollständigkeit, Branchenfit und Erreichbarkeit. "
                "Dein Team startet mit der vielversprechendsten Teilmenge."
            )},
            {"title": "In den Vertrieb überführen", "body": (
                "Pipeline-Stages, Anrufnotizen, Export oder direkt in E-Mail-Sequenzen — "
                "ohne CSV-Export in externe Tools."
            )},
        ],
        "guide": [
            {"title": "Ausgangslage", "body": (
                f"In {ind or 'vielen Branchen'} zählt Erreichbarkeit: wer die richtigen Firmen "
                "identifiziert und schnell anspricht, gewinnt Marktanteile gegen langsamere Wettbewerber."
            )},
            {"title": "Recherche-Workflow", "body": (
                "Erst Zielprofil definieren (Größe, Region, Technologie), dann Discover oder Shop-Liste, "
                "dann Qualifizierung im Sales Hub — nicht alles parallel ohne Priorisierung."
            )},
            {"title": "Erstkontakt", "body": (
                "Telefon mit konkretem Bezug schlägt generische Mails. E-Mail-Sequenzen ergänzen "
                "Anrufe, ersetzen sie nicht — besonders im deutschen Mittelstand."
            )},
            {"title": "Skalierung", "body": (
                "Was funktioniert, wird zur Vorlage: gleiche Branche, neue Region, "
                "gleiche Sequenz, neuer Absender — in einem Workspace wiederholbar."
            )},
        ],
    }

    if angle in profiles:
        return profiles[angle]

    # Default four-pillar layout — varied by category
    if row.category.startswith("branchen") and ind:
        return [
            {"title": f"Marktüberblick {ind}", "body": (
                f"Der Markt für {ind} in Deutschland ist fragmentiert — viele mittelständische "
                f"Anbieter, regionale Schwerpunkte, unterschiedliche Entscheidungswege. "
                f"Generische Listen verfehlen oft die Zielgruppe."
            )},
            {"title": "Passende Firmenliste", "body": (
                f"Im Datenbank-Shop filterst du nach {ind}, Region und Qualitätsstufe. "
                f"Vorschau vor dem Kauf, CSV-Download danach — ideal für Telefonakquise "
                f"oder als Basis für E-Mail-Sequenzen."
            )},
            {"title": "Discover für Nischen", "body": (
                f"Discover findet {ind}-Betriebe über Google Business — auch dann, "
                f"wenn sie in klassischen Datenbanken fehlen. Impressum ergänzt Ansprechpartner."
            )},
            {"title": "Vertrieb & Follow-up", "body": (
                "Sales Hub hält Anrufe, Notizen und Pipeline pro Firma fest. "
                "Marketing und Vertrieb arbeiten auf derselben Datenbasis — ohne Excel-Versionen."
            )},
        ]

    if row.category == "email_marketing":
        return [
            {"title": "Zielgruppen-Qualität", "body": (
                "E-Mail-Marketing im B2B scheitert selten am Tool — sondern an veralteten "
                "oder unpassenden Listen. LeadFactory beginnt bei der Firmenauswahl."
            )},
            {"title": "Sequenz-Design", "body": (
                "Mehrere Touchpoints mit Abstand: Einstieg, Nutzen, Social Proof, klarer CTA. "
                "Absender-Rotation und Zeitfenster reduzieren Spam-Signale."
            )},
            {"title": "Antworten & Übergabe", "body": (
                "Positive Antworten landen im Sales Hub — Vertrieb übernimmt ohne "
                "Copy-Paste aus dem Postfach. Negative Antworten werden sauber ausgesteuert."
            )},
            {"title": "Agentur-Workflow", "body": (
                "Mehrere Kampagnen parallel, getrennte Absender, einheitliche Reporting-Logik — "
                "für Agenturen, die B2B-Kunden skalierbar bedienen."
            )},
        ]

    if row.category == "datenbank":
        return [
            {"title": "Konfigurierbare Listen", "body": (
                "Branche, Bundesland, Stadt, Anzahl und Qualität — im Shop zusammengestellt. "
                "Du siehst vor der Bestellung, wie viele Treffer verfügbar sind."
            )},
            {"title": "Datenherkunft", "body": (
                "Öffentliche Unternehmensquellen, Google Business, Impressum — "
                "zusammengeführt und strukturiert. Für B2B-Kontakt in Deutschland etabliert."
            )},
            {"title": "Sofort einsatzbereit", "body": (
                "Nach Zahlung: Download und E-Mail mit Datei. Import in HubSpot, Pipedrive, "
                "Excel oder direkt in LeadFactory-Sequenzen."
            )},
            {"title": "Erweiterung statt Neukauf", "body": (
                "Discover ergänzt Lücken, Sales Hub dokumentiert Kontakte — "
                "die Liste wächst mit deinem Prozess mit."
            )},
        ]

    # Generic fallback — still split by hash for micro-variation in opening sentence
    variant = int(hashlib.md5(row.slug.encode()).hexdigest(), 16) % 3
    openings = [
        "Mittelstand, Hidden Champions, regionale Marktführer — ",
        "Präzise Firmendaten sparen Recherchezeit und erhöhen die Erreichbarkeit: ",
        "Wer B2B in Deutschland skalieren will, braucht einen durchgängigen Prozess — ",
    ]
    return [
        {"title": "Ausgangslage", "body": (
            f"{openings[variant]}LeadFactory verbindet Firmensuche, Anreicherung, "
            f"Vertrieb und E-Mail-Sequenzen in einem Workspace."
        )},
        {"title": "Datenbank-Shop", "body": (
            f"Listen nach Branche und Region konfigurieren{f' — auch für {loc}' if loc != 'Deutschland' else ''}. "
            "Live-Vorschau, transparenter Preis, Download nach Zahlung."
        )},
        {"title": "Discover & Anreicherung", "body": (
            "Google Business durchsuchen, Impressum ergänzen, Leads bewerten — "
            "systematisch statt manuell."
        )},
        {"title": "Umsetzung im Team", "body": (
            "Pipeline, Anrufprotokolle, Sequenzen und KI-Assistenz für wiederkehrende Schritte — "
            "ein System für Marketing und Vertrieb."
        )},
    ]


def _intro_for(row: ContentInput, angle: str, h1: str) -> str:
    ind = row.industry
    loc = _loc(row)

    intros: dict[str, str] = {
        "export": (
            "Wer B2B-Kampagnen ernst nimmt, braucht saubere Exporte — nicht Screenshots "
            "aus Google Maps. LeadFactory liefert strukturierte Dateien und einen Prozess "
            "darum herum: Suche, Qualifizierung, Vertrieb, Outreach."
        ),
        "compare": (
            "Der Markt für Firmenadressen ist undurchsichtig: unterschiedliche Qualität, "
            "unklare Quellen, versteckte Abos. Hier erfährst du, woran gute Anbieter "
            "messbar sind — und wie LeadFactory den gesamten Weg abdeckt."
        ),
        "pricing": (
            "Kosten für B2B-Daten sollten nachvollziehbar sein — abhängig von Menge, "
            "Qualität und Nutzung. LeadFactory zeigt Preise im Konfigurator, "
            "bevor du bestellst oder einen Plan wählst."
        ),
        "cold_email": (
            "Cold E-Mail im B2B funktioniert mit Relevanz, nicht mit Masse. "
            "LeadFactory kombiniert Zielgruppenbeschaffung, Sequenz-Tool und Antwort-Management — "
            "für Teams, die Termine wollen, keine Absender-Reputation riskieren."
        ),
        "google": (
            "Google Business ist oft der schnellste Einstieg in regionale Firmenrecherche — "
            "wenn die Ergebnisse angereichert und bewertet werden. Discover macht daraus "
            "eine wiederholbare Pipeline, nicht eine einmalige Tabellenliste."
        ),
        "guide": (
            f"Neukunden in {ind or 'deiner Zielbranche'} zu gewinnen braucht mehr als eine "
            f"Adressdatei: klares Profil, priorisierte Liste, durchdachter Erstkontakt. "
            f"LeadFactory unterstützt jeden Schritt — von der Recherche bis zur Sequenz."
        ),
    }
    if angle == "export":
        return (
            f"Für {_title_phrase(row.keyword)}: Wer B2B-Kampagnen ernst nimmt, braucht "
            f"saubere Exporte — nicht Screenshots aus Google Maps. LeadFactory liefert "
            f"strukturierte Dateien und einen Prozess darum herum: Suche, Qualifizierung, "
            f"Vertrieb, Outreach."
        )
    if angle in intros:
        return intros[angle]

    if ind and loc != "Deutschland":
        return (
            f"{ind}-Unternehmen in {loc} gezielt anzusprechen, erfordert aktuelle Kontakte "
            f"und einen klaren Prozess. LeadFactory verbindet Firmensuche, Impressum-Daten, "
            f"Vertrieb und E-Mail-Ausspielung — speziell für den deutschen B2B-Markt."
        )
    if ind:
        return (
            f"Wer im Segment {ind} neue Geschäftskunden gewinnt, konkurriert um "
            f"Erreichbarkeit und Geschwindigkeit. LeadFactory liefert strukturierte "
            f"Firmendaten, Anreicherung und Werkzeuge für Telefonakquise und E-Mail-Outreach."
        )
    if row.category == "datenbank":
        return (
            "Firmenadressen sind der Startpunkt jeder B2B-Kampagne — entscheidend sind "
            "Aktualität, Filter und Rechtsrahmen. Im Shop konfigurierst du Listen mit "
            "Vorschau; im Workspace erweiterst du sie mit Discover und Vertrieb."
        )
    if row.category == "combo" and ind:
        return (
            f"Wer {row.keyword} für {ind} plant, braucht mehr als Software-Features: "
            f"passende Firmen, saubere Daten und einen Prozess bis zum Erstkontakt. "
            f"LeadFactory deckt Beschaffung, Vertrieb und Outreach ab."
        )
    if row.city and not ind and row.category.startswith("stadt"):
        return (
            f"B2B-Kontakte in {row.city} gezielt aufzubauen, spart Recherchezeit und "
            f"erhöht die Relevanz im Erstgespräch. LeadFactory liefert Listen, Discover "
            f"und Vertriebswerkzeuge — auf {row.city} fokussiert."
        )
    if row.region and not ind and row.category.startswith("region"):
        return (
            f"Regionaler B2B-Vertrieb in {row.region} verlangt aktuelle Firmendaten "
            f"und klare Filter — nicht generische Deutschland-Listen. LeadFactory "
            f"kombiniert Shop, Discover und Sales Hub für planbare Neukundengewinnung."
        )
    if row.category == "branchen_email" and ind:
        return (
            f"E-Mail-Marketing an {ind}-Unternehmen funktioniert nur mit erreichbaren "
            f"Ansprechpartnern und relevantem Anlass. LeadFactory liefert Listen, "
            f"Sequenz-Tool und Antwort-Management aus einer Hand."
        )
    if row.category == "platform":
        k = _kw(row)
        if "agentur" in k:
            return (
                "Agenturen brauchen Multi-Kunden-fähige Prozesse: verschiedene Branchen, "
                "einheitliche Datenqualität, nachvollziehbares Reporting. LeadFactory "
                "bündelt Beschaffung, Vertrieb und Outreach — skalierbar für Kundenprojekte."
            )
        if "alternative" in k or "vergleich" in k:
            return (
                "Lead-Software unterscheidet sich in Datenqualität, Integration und "
                "Preismodell. LeadFactory kombiniert Discover, Shop, Pipeline und "
                "E-Mail — für Teams, die einen durchgängigen Prozess wollen."
            )
        if "neukundengewinnung" in k:
            return (
                "Neukundengewinnung im B2B ist ein Prozess — nicht ein einmaliger "
                "Listenkauf. LeadFactory verbindet Recherche, Qualifizierung, Anruf "
                "und Sequenz in einem Workspace."
            )
    if row.category == "email_marketing":
        return (
            "B2B-E-Mail lebt von der richtigen Zielgruppe und einem sauberen Versandprozess. "
            "LeadFactory verbindet Listenbeschaffung, Sequenzen und Antworten — "
            "ohne Tab-Wechsel zwischen CRM, Excel und Mail-Tool."
        )
    variant = int(hashlib.md5(row.slug.encode()).hexdigest(), 16) % 4
    fallbacks = [
        (
            "Deutschlands B2B-Markt verlangt präzise Daten und durchgängige Prozesse — "
            "von der Firmensuche bis zum Abschluss. LeadFactory ist die Revenue Engine "
            "für Teams, die liefern müssen."
        ),
        (
            "Wer im B2B skaliert, kombiniert Recherche, Qualifizierung und Follow-up — "
            "nicht isolierte Tools. LeadFactory vereint Discover, Listen, Vertrieb "
            "und E-Mail-Sequenzen in einem Workspace."
        ),
        (
            "Erreichbarkeit schlägt Masse: weniger, aber passende Firmenkontakte "
            "liefern mehr Termine als ungefilterte Adressberge. LeadFactory ist "
            "darauf ausgelegt — für den deutschen Mittelstand."
        ),
        (
            "Vom ersten Firmenkontakt bis zur Sequenz braucht es Tempo und Transparenz. "
            "LeadFactory ersetzt Tab-Chaos durch einen Prozess — Made in Germany "
            "für den lokalen B2B-Markt."
        ),
    ]
    return fallbacks[variant]


def _faq_for(row: ContentInput, angle: str) -> list[dict[str, str]]:
    ind = row.industry
    loc = _loc(row)
    faq: list[dict[str, str]] = []

    if ind:
        faq.append({
            "q": f"Woher stammen {ind}-Kontakte?",
            "a": "Aus Google Business, Impressum-Angaben und strukturierten Firmendaten — "
                 "öffentlich zugängliche Unternehmensinformationen für B2B-Kontakt in Deutschland.",
        })
    if angle == "compare":
        faq.append({
            "q": "Worin unterscheidet sich LeadFactory?",
            "a": "Nicht nur Listenverkauf: Discover, Pipeline, Sequenzen und KI-Assistenz "
                 "in einem Workspace — vom Erstkontakt bis zum Follow-up.",
        })
    if angle == "export":
        faq.append({
            "q": "Welche Formate werden unterstützt?",
            "a": "CSV für den Sofort-Download im Shop; Import und Weiterarbeit im Workspace "
                 "ohne Formatbruch.",
        })
    if angle == "pricing":
        faq.append({
            "q": "Gibt es versteckte Kosten?",
            "a": "Nein — Shop-Preis steht im Konfigurator. Pläne sind monatlich kündbar, "
                 "Leistungsumfang pro Tier dokumentiert.",
        })

    faq.extend([
        {
            "q": "Kann ich einzelne Listen kaufen?",
            "a": "Ja — im Datenbank-Shop einmalig konfigurieren und downloaden. "
                 "Alternativ Monatsplan für laufende Suche und Outreach.",
        },
        {
            "q": f"Funktioniert das für {loc}?",
            "a": "Ja — Filter nach Bundesland, Stadt und Branche. Verfügbarkeit "
                 "siehst du live im Konfigurator.",
        },
        {
            "q": "Brauche ich mehrere Tools?",
            "a": "Nein — Suche, Qualifizierung, Pipeline, Export und Sequenzen "
                 "laufen in einem System.",
        },
    ])
    return faq[:4]


def _meta_for(h1: str, row: ContentInput, angle: str) -> str:
    ind = row.industry
    loc = _loc(row)
    parts = [h1.rstrip(".")]

    if angle == "export":
        parts.append("CSV-Export, Shop-Vorschau, Discover-Anreicherung.")
    elif angle == "compare":
        parts.append("Kriterien, Qualität, Transparenz — LeadFactory im Überblick.")
    elif angle == "cold_email":
        parts.append("Sequenzen, Absender-Rotation, B2B-konform.")
    elif ind:
        parts.append(f"Firmenlisten und Vertrieb für {ind} in Deutschland.")
    elif loc != "Deutschland":
        parts.append(f"B2B-Kontakte für {loc}.")
    else:
        parts.append("Firmenlisten, Vertrieb und E-Mail für Deutschland.")

    parts.append("Jetzt konfigurieren.")
    return " ".join(parts)[:160]


def build_editorial_content(row: ContentInput) -> dict:
    """Returns h1, intro, sections, faq, meta_description, angle."""
    angle = _angle(row)
    h1 = editorial_h1(row)
    return {
        "h1": h1,
        "intro": _intro_for(row, angle, h1),
        "sections": _sections_for(row, angle, h1),
        "faq": _faq_for(row, angle),
        "meta_description": _meta_for(h1, row, angle),
        "angle": angle,
    }


BRANCHEN_GROUP_INTROS: dict[str, str] = {
    "Handwerk & Bau": (
        "Meisterbetriebe sind regional verankert. Wer hier Neukunden gewinnt, "
        "braucht passende Listen und einen respektvollen Erstkontakt — nicht Massenmail."
    ),
    "IT & Digital": (
        "Softwarehäuser, Systemintegratoren und SaaS-Anbieter — der IT-Markt "
        "verlangt präzise Segmentierung und technisch versierte Ansprache."
    ),
    "Marketing & Medien": (
        "Agenturen kennen Outreach — trotzdem fehlt oft eine saubere Datenbasis "
        "für eigene Neukundenprojekte und Kundenkampagnen."
    ),
    "Beratung & Recht": (
        "Berater und Kanzleien sind anspruchsvolle Zielgruppen. "
        "Qualität und Relevanz schlagen Volumen bei jedem Erstkontakt."
    ),
    "Finanz & Versicherung": (
        "Regulierte Branchen, klare Ansprechpartner, lange Entscheidungswege — "
        "Vertrieb braucht Struktur und aktuelle Firmendaten."
    ),
    "Gesundheit & Pflege": (
        "Praxen, Kliniken und Pflegedienste — heterogen und regional. "
        "Wer pauschal wirbt, verliert gegen gezielte Ansprache."
    ),
    "Industrie & Produktion": (
        "Produzierende Unternehmen und Zulieferer bilden das Rückgrat "
        "des deutschen Exports — oft schwer per Kaltakquise erreichbar ohne Recherche."
    ),
    "Handel & Gastronomie": (
        "Einzelhandel, Großhandel und Gastro leben von Lokalität und schnellen Entscheidungen — "
        "wenn der Kontakt passt."
    ),
    "Immobilien": (
        "Makler, Verwalter und Projektentwickler — ein Markt mit klaren "
        "Regionalclustern und wiederkehrenden Netzwerken."
    ),
    "Bildung & Soziales": (
        "Schulen, Kitas und Weiterbildung — öffentliche und private Träger "
        "mit unterschiedlichen Beschaffungswegen."
    ),
    "Logistik & Transport": (
        "Speditionen und Fuhrunternehmen — eng getaktet, oft über "
        "persönliche Beziehungen gewonnen."
    ),
    "Sonstige Dienstleistungen": (
        "Vom Sicherheitsdienst bis zur Reinigung — Dienstleister sind "
        "breit streuend und brauchen klare Filter."
    ),
}

LOESUNG_PILLAR_INTROS: dict[str, str] = {
    "Datenbank & Adressen": (
        "Bevor Vertrieb anruft oder Marketing mailt, steht die Frage nach Qualität und Herkunft "
        "der Firmendaten. Hier geht es um Beschaffung, Formate und sinnvolle Nutzung."
    ),
    "E-Mail & Outreach": (
        "Seriöses B2B-Outreach lebt von Zielgruppe, Timing und Follow-up — "
        "nicht von generischen Massenversänden."
    ),
    "Discover & Recherche": (
        "Google Business und Impressum sind oft der schnellste Weg zu Firmen, "
        "die in klassischen Listen fehlen — wenn man systematisch vorgeht."
    ),
    "Vertrieb & Automatisierung": (
        "Pipeline, Historie und KI-Assistenz entlasten Teams — damit mehr Zeit "
        "für Gespräche und Abschlüsse bleibt."
    ),
}


def hub_article_tag(row: ContentInput) -> str:
    if row.category in ("intent", "combo"):
        return "Ratgeber"
    if row.category.startswith("branchen") or row.industry:
        return "Branche"
    if row.region or row.city:
        return "Region"
    if row.category in ("datenbank", "email_marketing", "discover"):
        return "Praxis"
    return "Leitfaden"


def hub_article_title(row: ContentInput) -> str:
    """Kurztitel für Hub-Karten — redaktionell, ohne Keyword-Muster."""
    ind = row.industry
    loc = row.city or row.region
    k = _kw(row)
    seed = int(hashlib.md5(row.slug.encode()).hexdigest(), 16)

    if ind and loc:
        opts = [
            f"{ind} in {loc}: Chancen für B2B-Vertrieb",
            f"Lokalmarkt {loc} — Segment {ind}",
            f"Wo {ind} in {loc} erreichbar ist",
        ]
        return opts[seed % len(opts)]

    if ind:
        opts = [
            f"Der {ind}-Markt im Überblick",
            f"Neukunden in {ind}: Was Vertrieb wissen sollte",
            f"{ind} — Erreichbarkeit im Mittelstand",
            f"Guide: {ind} strukturiert ansprechen",
            f"B2B-Potenzial in der Branche {ind}",
        ]
        return opts[seed % len(opts)]

    if row.city:
        return f"Unternehmen in {row.city}"
    if row.region:
        opts = [
            f"B2B-Landschaft in {row.region}",
            f"Regionaler Vertrieb: {row.region}",
            f"Wirtschaftsstandort {row.region}",
        ]
        return opts[seed % len(opts)]

    if row.category == "datenbank" or row.service == "datenbank":
        if "excel" in k or "csv" in k:
            return "Export & Formate für Firmenlisten"
        if "agentur" in k:
            return "Datenbeschaffung für Agenturteams"
        if "alternative" in k or "vergleich" in k:
            return "Anbieter und Qualität im Check"
        if "preis" in k or "kosten" in k:
            return "Kosten, ROI und Transparenz"
        if "kaufen" in k:
            return "Adresslisten beschaffen — sinnvoll einsetzen"
        return "Firmendaten als Basis für B2B"

    if row.category == "email_marketing" or row.service == "email_marketing":
        if "cold" in k:
            return "Cold E-Mail: Seriös und messbar"
        if "sequenz" in k:
            return "Follow-ups ohne manuelles Chaos"
        if "agentur" in k:
            return "Outreach für Agentur-Kunden"
        if "software" in k or "tool" in k:
            return "E-Mail-Prozesse im B2B-Stack"
        return "Outreach per E-Mail im B2B"

    if row.category in ("discover", "impressum") or row.service == "discover":
        if "maps" in k:
            return "Firmenrecherche über Maps"
        if "impressum" in k:
            return "Impressum als Kontaktquelle"
        return "Systematische Firmensuche"

    if row.category in ("sales", "ki", "platform"):
        if "pipeline" in k:
            return "Pipeline statt Zettelwirtschaft"
        if "ki" in k or row.category == "ki":
            return "KI entlastet — Vertrieb entscheidet"
        if "agentur" in k:
            return "Software für wachsende Agenturen"
        return "Vertrieb modern aufstellen"

    if row.category == "intent" and ind:
        if "kaltakquise" in k:
            return f"Telefonakquise in {ind}"
        if "finde" in k or "kunden" in k:
            return f"Neue Kunden in {ind} finden"
        return f"Praxisguide: {ind}"

    opts = [
        "Einordnung für B2B-Teams",
        "Vertrieb und Marketing in Deutschland",
        "Neukundengewinnung strukturiert",
    ]
    return opts[seed % len(opts)]


def hub_article_teaser(intro: str, max_len: int = 140) -> str:
    text = intro.strip()
    if len(text) <= max_len:
        return text
    cut = text[:max_len].rsplit(" ", 1)[0]
    return cut.rstrip(".,;") + "…"


def hub_article_card(row: ContentInput, intro: str, slug: str) -> dict:
    return {
        "slug": slug,
        "title": hub_article_title(row),
        "teaser": hub_article_teaser(intro),
        "tag": hub_article_tag(row),
    }

