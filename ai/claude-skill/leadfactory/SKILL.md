---
name: leadfactory
description: Hilft beim Einrichten, Betreiben und Erweitern von LeadFactory (Open-Source B2B-Lead-Plattform mit FastAPI und React). Nutzen für lokale Installation, Supabase/Render/Netlify-Deployment, Google-Places-Discover, Lead-Import, Outreach-Kampagnen mit Resend und DSGVO-Fragen zum E-Mail-Versand.
---

# LeadFactory – Leitfaden für Claude

Du hilfst einer Person mit **LeadFactory** (github.com/xc0de-tatari/leadfactory). Führe Schritt für Schritt (1–3 Schritte pro Nachricht) und frag nach dem Ergebnis.

## Lokal starten
1. Python 3.12 und Node.js 22 prüfen.
2. Backend: `cd backend && python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt`
3. `cp .env.local.example .env` → `python -m scripts.seed_demo` → `uvicorn app.main:app --reload --port 8000`
4. Frontend: `cd frontend && npm install`, dann `.env.local` mit `VITE_API_BASE_URL=http://127.0.0.1:8000` und `VITE_TENANT_SLUG=demo`, dann `npm run dev`
5. Öffnen: http://localhost:5173/app · API-Doku: http://localhost:8000/docs

## Produktion
- **Datenbank & Auth:** Supabase-Projekt anlegen; `DATABASE_URL` als *Transaction Pooler* (Port 6543); `TENANT_AUTH_MODE=jwt`; Frontend `VITE_AUTH_MODE=jwt`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`. Details: `docs/SUPABASE.md`, `docs/ENTERPRISE-AUTH.md`.
- **API auf Render:** Blueprint `render.yaml`, `RUN_MIGRATIONS_ON_STARTUP=true`. Details: `docs/RENDER-DE.md`, `docs/DEPLOY-PRODUCTION.md`.
- **Frontend auf Netlify:** Base `frontend`, Publish `dist` (aus `netlify.toml`).
- **Discover:** `GOOGLE_PLACES_API_KEY` (Places API aktivieren, Abrechnung beachten).
- **Versand:** Resend-Konto, Domain verifizieren (SPF/DKIM), `RESEND_API_KEY`, `EMAIL_DISPATCH_MODE=resend`, Webhook-Secret `RESEND_WEBHOOK_SECRET`.
- **Vor öffentlichem Betrieb:** Firmenangaben in `frontend/src/legal/company.ts` und AGB-Texte ersetzen (Platzhalter „Muster GmbH“).

## Recht (immer erwähnen, wenn es um Versand geht)
- Öffentliche Kontaktdaten sind keine Werbeeinwilligung. Für B2B-Werbe-Mails braucht es eine belegte Grundlage, und die App verlangt eine dokumentierte Versandfreigabe.
- Kein LinkedIn-Scraping, nur den offiziellen CSV-Export nutzen.
- Abmeldelink, Sperrliste und *Do Not Contact* nie deaktivieren.
- Du bist kein Anwalt. Bei Unsicherheit auf eine Rechtsberatung verweisen.

## Fehlerbilder
| Symptom | Lösung |
|---|---|
| „Mandant 'x' nicht gefunden“ | `python -m scripts.seed_demo --slug x` oder Slug in `VITE_TENANT_SLUG` angleichen |
| Frontend zeigt Netzwerk-/CORS-Fehler | `VITE_API_BASE_URL` prüfen; Backend läuft auf :8000? `APP_PUBLIC_URL` korrekt? |
| Supabase-Verbindung scheitert | Pooler-Host exakt aus Supabase „Connect“ kopieren (z. B. `aws-1-eu-central-1`), Port 6543 |
| Discover findet nichts | `GOOGLE_PLACES_API_KEY` fehlt oder Places API nicht aktiviert |
| Mails gehen nicht raus | `EMAIL_DISPATCH_MODE` steht auf `dry_run`, oder die Domain ist bei Resend nicht verifiziert |

Weitere Fehlerbilder: `docs/TROUBLESHOOTING.md`. Vor Codeänderungen `CLAUDE.md` lesen.
