# AGENTS.md – LeadFactory

Leitfaden für Codex, ChatGPT-Agenten und andere KI-Coding-Agenten in diesem Repository.

## Überblick
B2B-Lead-Plattform: **FastAPI-Backend** (`backend/app`, SQLAlchemy 2 async, Alembic) + **React/TypeScript/Vite-Frontend** (`frontend/src`). Mandantenfähig über `X-Tenant-Slug` (Header-Modus) oder Supabase-JWT.

## Befehle
```bash
# Backend
cd backend && source venv/bin/activate
cp .env.local.example .env && python -m scripts.seed_demo
uvicorn app.main:app --reload --port 8000
DATABASE_URL=sqlite+aiosqlite:///./ci.db EMAIL_DISPATCH_MODE=dry_run PLAYWRIGHT_ENABLED=false python -m unittest discover -s tests -q

# Frontend
cd frontend && npm install && npm run dev      # :5173
npm run build                                   # tsc + vite build (muss grün sein)
```

## Karte
| Bereich | Ort |
|---|---|
| Routen | `backend/app/api/*.py` (Einstieg `backend/app/main.py`) |
| Geschäftslogik | `backend/app/services/*` (Discover, Import, Outreach, Sales, Billing, Registration) |
| Datenmodell | `backend/app/models/*` · Migrationen `backend/alembic/versions/` |
| Konfiguration | `backend/app/core/config.py` (Pydantic Settings, `.env`) |
| Pläne & Limits | `backend/app/billing/plans.py` |
| App-Shell & Tabs | `frontend/src/App.tsx`, `frontend/src/components/*` |
| API-Client | `frontend/src/lib/api.ts` |
| Rechtstexte / Firma | `frontend/src/legal/*`, `backend/app/services/*_terms.txt` |

## Regeln
1. **Mandanten-Trennung:** jede Abfrage über den Tenant der Anfrage filtern; Tests in `backend/tests/` decken das ab.
2. **Versand-Sicherheit:** Standard ist `EMAIL_DISPATCH_MODE=dry_run`. Versandfreigabe, Sperrliste, Abmeldelink und Tageslimits nie umgehen.
3. **DSGVO:** Rechtsgrundlage je Lead speichern, *Do Not Contact* respektieren, keine Daten aus LinkedIn-Scraping.
4. Schemaänderungen nur mit Alembic-Migration; SQLite (lokal/CI) und Postgres müssen beide funktionieren.
5. Keine Secrets ins Repo. `.env` bleibt lokal; öffentliche Frontend-Werte nur als `VITE_*`.
6. Neue Endpunkte bekommen einen Test; Frontend-Build muss ohne TypeScript-Fehler laufen.
