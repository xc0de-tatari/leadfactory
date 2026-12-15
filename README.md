<div align="center">

<img src="docs/assets/cover.jpg" alt="LeadFactory – Open-Source B2B Lead Intelligence" width="100%">

<br>

# LeadFactory

**B2B Lead Intelligence für den deutschen Markt: Unternehmen finden, Kontakte anreichern, Vertrieb steuern und E-Mail-Kampagnen DSGVO-bewusst versenden. Alles in einem mandantenfähigen Workspace.**

[![License: MIT](https://img.shields.io/badge/License-MIT-14b8a6.svg?style=for-the-badge&labelColor=05100f)](LICENSE)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-14b8a6.svg?style=for-the-badge&labelColor=05100f&logo=fastapi&logoColor=white)](backend)
[![React](https://img.shields.io/badge/React-Vite%20·%20TS-14b8a6.svg?style=for-the-badge&labelColor=05100f&logo=react&logoColor=white)](frontend)
[![Tests](https://img.shields.io/badge/Backend%20Tests-229%20passing-14b8a6.svg?style=for-the-badge&labelColor=05100f)](#entwickeln)

[**Schnellstart**](#schnellstart-lokal-in-5-minuten) · [**Galerie**](#galerie) · [**Architektur**](#architektur) · [**KI-Leitfäden**](#mit-chatgpt-oder-claude-arbeiten) · [**Recht & DSGVO**](#recht--dsgvo)

</div>

---

## Module

| | Modul | Was es kann |
|:---:|---|---|
| 🏠 | **Home** | Morgen-Check-in mit Live-KPIs, Agenda und *KI-Joystick*: geführte Playbooks statt Chat-Roulette |
| 🔭 | **Discover** | Zielgruppe zusammenstellen (Branchen × Region), Google-Places-Suche mit Impressum-Anreicherung, Ergebnisse als Datenbank speichern |
| 📥 | **Direct Leads** | Domain-Listen, CSV/Excel oder LinkedIn-Export importieren, mit Vorschau, Duplikat-Prüfung und Review |
| 🧾 | **Impressum-Scanner** | Extrahiert öffentlich angegebene Kontaktdaten: E-Mail, Telefon, Adresse, HRB, Geschäftsführung |
| 🗂 | **Leads** | Lead-Gruppen, Filter (Bundesland, PLZ, Branche, Score, Kontaktdaten), Bulk-Aktionen, Streaming-Export CSV/XLSX/JSON |
| 🤝 | **Sales Hub** | Pipeline per Drag & Drop, Aufgaben, Termine, Anruf-Historie und Timeline je Lead |
| ✉️ | **Outreach** | Kampagnen mit bis zu 3 Schritten, Absender- und Domain-Setup (Resend), Tageslimits, Sperrliste, Abmeldelink, Antwort-Erkennung |
| 📡 | **Pulse** | Live-Monitor für Scraping-Läufe, Importe und Anreicherungen |
| 🛒 | **Datenkatalog** | Optional: verfügbare Datenbanken mit Vorschau, Warenkorb, Stripe-Checkout und festem Kaufsnapshot |
| 🏢 | **Multi-Tenant** | Workspaces mit Rollen (Owner/Admin/Member), Supabase-JWT oder Header-Modus für die Entwicklung |

## Galerie

| | |
|:---:|:---:|
| <img src="docs/assets/gallery/02-home.jpg" alt="Home – Morgen-Check-in"> | <img src="docs/assets/gallery/03-discover.jpg" alt="Discover – Zielgruppe"> |
| **Home.** KPIs, Agenda, KI-Joystick | **Discover.** Zielgruppe in einer klaren Suche |
| <img src="docs/assets/gallery/04-leads.jpg" alt="Leads"> | <img src="docs/assets/gallery/05-sales-hub.jpg" alt="Sales Hub"> |
| **Leads.** Score, Kontakt, Standort, Status | **Sales Hub.** Pipeline, Aufgaben, Termine |
| <img src="docs/assets/gallery/06-kampagne.jpg" alt="Kampagne"> | <img src="docs/assets/gallery/01-landingpage.jpg" alt="Landingpage"> |
| **Outreach.** Zielgruppe, Sequenz, Start | **Landingpage.** Konto erstellen, Datenkatalog |

<sub>Screenshots mit fiktiven Demo-Daten (`python -m scripts.seed_demo`).</sub>

## Schnellstart (lokal in 5 Minuten)

**Voraussetzungen:** Python 3.12, Node.js 22.

```bash
git clone https://github.com/xc0de-tatari/leadfactory.git
cd leadfactory

# 1 · Backend
cd backend
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.local.example .env              # SQLite, Header-Modus, Versand im Trockenlauf
python -m scripts.seed_demo             # Demo-Workspace + fiktive Beispiel-Leads
uvicorn app.main:app --reload --port 8000

# 2 · Frontend (zweites Terminal)
cd frontend
npm install
printf 'VITE_API_BASE_URL=http://127.0.0.1:8000\nVITE_TENANT_SLUG=demo\n' > .env.local
npm run dev                              # → http://localhost:5173/app
```

API-Dokumentation: **http://localhost:8000/docs** (OpenAPI/Swagger).

## Architektur

```mermaid
flowchart LR
    subgraph FE["Frontend · React + TypeScript + Vite + Tailwind"]
        APP["/app · Home · Discover · Leads · Sales Hub · Outreach · Pulse"]
        LP["Landing · Datenkatalog · SEO-Seiten"]
    end
    subgraph BE["Backend · FastAPI"]
        API["REST-API /api/*"]
        SVC["Services · Discover · Import · Outreach · Sales · Billing"]
        JOBS["Jobs · Scraper (httpx + Playwright) · E-Mail-Dispatcher"]
    end
    DB[("PostgreSQL / Supabase<br>oder SQLite lokal")]
    APP & LP --> API --> SVC --> DB
    SVC --> JOBS
    JOBS --> GP["Google Places API"]
    JOBS --> WEB["Impressum-Seiten"]
    SVC --> RS["Resend · Versand & Webhooks"]
    SVC --> ST["Stripe · optional"]
    API -. JWT .-> SB["Supabase Auth"]
```

| Schicht | Technik |
|---|---|
| **Frontend** | React 19, TypeScript, Vite 6, Tailwind 3. Gehostet z. B. auf Netlify (`netlify.toml`) |
| **Backend** | FastAPI, SQLAlchemy 2 (async), Alembic-Migrationen, Pydantic 2 |
| **Daten** | PostgreSQL (Supabase-Pooler) in Produktion, SQLite lokal und in CI |
| **Scraping** | httpx + BeautifulSoup, optional Playwright für JS-Seiten, Rate-Limits über `REQUEST_DELAY_MS` |
| **Versand** | Resend mit Domain-Verifizierung, Sperrliste, Tageslimits je Absender und Kampagne, `dry_run` als Standard |
| **Auth** | `TENANT_AUTH_MODE=header` (Entwicklung) oder `jwt` (Supabase Auth, Enterprise) |
| **Deployment** | Render (`render.yaml`) für die API, Netlify für das Frontend. Siehe [`docs/DEPLOY-PRODUCTION.md`](docs/DEPLOY-PRODUCTION.md) |

```
leadfactory/
├── backend/
│   ├── app/            # api/ · services/ · models/ · billing/ · core/
│   ├── alembic/        # Migrationen
│   ├── scripts/        # seed_demo, check_setup, migrate, …
│   └── tests/          # 229 Tests (unittest)
├── frontend/src/       # components/ · pages/ · landing/ · lib/ · legal/
├── docs/               # Setup, Multi-Tenant, Enterprise-Auth, Deploy, Troubleshooting
├── ai/                 # Leitfäden für ChatGPT & Claude
└── CLAUDE.md · AGENTS.md
```

## Konfiguration

| Datei | Zweck |
|---|---|
| [`backend/.env.local.example`](backend/.env.local.example) | Minimal für lokal (SQLite, ohne externe Dienste) |
| [`backend/.env.example`](backend/.env.example) | Vollständig: Supabase, Google Places, Resend, Stripe, Limits |
| [`frontend/.env.example`](frontend/.env.example) | API-URL, Mandant, optional Supabase-Auth |

**Vor dem öffentlichen Betrieb** eigene Unternehmensangaben eintragen: [`frontend/src/legal/company.ts`](frontend/src/legal/company.ts) sowie die AGB-Texte in `frontend/src/legal/` und `backend/app/services/*_terms.txt`. Die Repo-Version enthält Platzhalter (*Muster GmbH*).

## Recht & DSGVO

> LeadFactory ist ein Werkzeug. Für die rechtmäßige Nutzung bist du selbst verantwortlich. Das hier ist keine Rechtsberatung.

- **Öffentlich sichtbare Kontaktdaten sind keine Werbeeinwilligung.** E-Mail-Marketing braucht eine belegte Rechtsgrundlage. Die App verlangt standardmäßig eine dokumentierte Versandgrundlage je Empfänger ([Details](docs/email/marketing-eligibility.md)).
- **LinkedIn-Scraping** verstößt gegen die LinkedIn-AGB. Nutze den offiziellen CSV-Export.
- **Google Places**: Speicherung, Export und Weiterverkauf unterliegen den Google-Vertragsbedingungen.
- Je Lead wird eine **Rechtsgrundlage (Art. 6 DSGVO)** gespeichert. Widersprüche führen zum Status *Do Not Contact* und zum Eintrag in die Sperrliste.

## Mit ChatGPT oder Claude arbeiten

| Für | Datei | Nutzung |
|---|---|---|
| **Claude Code** | [`CLAUDE.md`](CLAUDE.md) | Wird beim Öffnen des Repos automatisch gelesen |
| **Codex / Agenten** | [`AGENTS.md`](AGENTS.md) | Wird automatisch gelesen |
| **Claude (claude.ai)** | [`ai/claude-skill/leadfactory/SKILL.md`](ai/claude-skill/leadfactory/SKILL.md) | Als Skill hochladen. Hilft bei Setup, Kampagnen und Fehlern |
| **ChatGPT** | [`ai/chatgpt-anleitung.md`](ai/chatgpt-anleitung.md) | In ein ChatGPT-Projekt bzw. einen Custom GPT einfügen |

📦 **Alles in einem Paket:** [`downloads/leadfactory-ai-kit.zip`](downloads/leadfactory-ai-kit.zip)

## Entwickeln

```bash
# Backend-Tests (wie in CI)
cd backend && DATABASE_URL=sqlite+aiosqlite:///./ci.db EMAIL_DISPATCH_MODE=dry_run PLAYWRIGHT_ENABLED=false \
  python -m unittest discover -s tests -q

# Frontend-Build inkl. Typecheck
cd frontend && npm run build
```

CI läuft über [GitHub Actions](.github/workflows/quality.yml) bei jedem Push und Pull Request.

## Lizenz

[MIT](LICENSE) © 2026 Taleb Tatari

---

<div align="center">
<sub>Gebaut von <a href="https://github.com/xc0de-tatari"><b>Taleb Tatari</b></a> · Founder &amp; CTO von <a href="https://dispo-hub.de">DispoHub</a>, dem TMS für Transport &amp; Logistik</sub>
</div>
