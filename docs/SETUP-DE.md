# Setup Schritt für Schritt (Supabase + Render + Netlify)

Domain: **https://leadfactory.example** (Netlify)  
Supabase: **https://your-project-ref.supabase.co**

---

## Teil A – Supabase (nur Werte **kopieren**, nichts „einbauen“)

Du musst in Supabase **nichts programmieren**. Du holst nur 3 Secrets und trägst sie in Render + `backend/.env` ein.

### A1 – Zahnrad „Project Settings“ → **API**

Öffne: [supabase.com/dashboard/project/your-project-ref/settings/api](https://supabase.com/dashboard/project/your-project-ref/settings/api)

| Was du siehst | Variable | Wohin kopieren |
|---------------|----------|----------------|
| **Project URL** | `SUPABASE_URL` | Render + `backend/.env` → `https://your-project-ref.supabase.co` |
| **anon public** (Reveal) | `SUPABASE_ANON_KEY` | `backend/.env` (später Auth); optional Render |
| **service_role secret** (Reveal) | `SUPABASE_SERVICE_ROLE_KEY` | **Render** + `backend/.env` – **geheim** |

### A2 – Zahnrad → **Database** → Connection string

Öffne: [supabase.com/dashboard/project/your-project-ref/settings/database](https://supabase.com/dashboard/project/your-project-ref/settings/database)

1. Tab **Connection string**
2. Typ: **URI**
3. Modus: **Transaction** (Port **6543**, Pooler)
4. Passwort eingeben (oder **Reset database password**)
5. Ganze Zeile kopieren → Variable **`DATABASE_URL`**

Sieht ungefähr so aus:

```text
postgresql://postgres.your-project-ref:DEIN_PASSWORT@aws-0-eu-central-1.pooler.supabase.com:6543/postgres
```

**Wichtig:** Host/Region exakt aus dem Dashboard – nicht raten.

### A3 – Migration (Tabellen anlegen) – **einmalig**

Das machst du **nicht** im Supabase-UI, sondern auf deinem Mac:

```bash
cd backend
# .env mit DATABASE_URL (Supabase) + Keys füllen
source venv/bin/activate
./scripts/check_setup.py    # alles grün?
./scripts/migrate.sh        # erstellt leads, scrape_jobs, …
```

Danach in Supabase → **Table Editor** siehst du die Tabellen `leads`, `scrape_jobs`, …

---

## Teil B – `backend/.env` (lokal)

Datei: `backend/.env` (liegt nur auf deinem Rechner, nicht auf GitHub).

```env
SUPABASE_URL=https://your-project-ref.supabase.co
SUPABASE_ANON_KEY=eyJ...        # von API → anon
SUPABASE_SERVICE_ROLE_KEY=eyJ... # von API → service_role
DATABASE_URL=postgresql://postgres.your-project-ref:...@....:6543/postgres

GOOGLE_PLACES_API_KEY=...       # hast du schon
RUN_MIGRATIONS_ON_STARTUP=false
```

**Aktuell bei dir:** noch **SQLite** in `DATABASE_URL` – für Production musst du die Supabase-URI eintragen (siehe A2).

---

## Teil C – Render (Backend) – Environment

Render Dashboard → dein Web Service → **Environment** → **Add Environment Variable**

| Key | Value |
|-----|--------|
| `DATABASE_URL` | gleiche URI wie in A2 |
| `SUPABASE_URL` | `https://your-project-ref.supabase.co` |
| `SUPABASE_SERVICE_ROLE_KEY` | von A1 service_role |
| `GOOGLE_PLACES_API_KEY` | dein Google Key |
| `RUN_MIGRATIONS_ON_STARTUP` | `true` beim **ersten** Deploy, danach `false` |
| `OPENAI_API_KEY` | von [platform.openai.com](https://platform.openai.com/api-keys) — Pflicht für KI-Joystick / Text-Verfeinerung |
| `OPENAI_MODEL` | `gpt-5-mini` (Default in `render.yaml`) |
| `OPENAI_MODEL_FALLBACK` | `gpt-4o-mini` |

Lokal in `backend/.env` dieselben drei Zeilen. Nach Änderung Backend neu starten (`./start-dev.sh`).

**Build & Start** (falls noch nicht):

- Root Directory: `backend`
- Build: `pip install -r requirements.txt && playwright install chromium`
- Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`

Nach Deploy: URL kopieren → z. B. `https://lead-factory-xxxx.onrender.com`

Test: `https://DEINE-URL.onrender.com/api/health`

---

## Teil D – Netlify (hast du schon)

| Key | Value |
|-----|--------|
| `VITE_API_BASE_URL` | **exakt** deine Render-URL, ohne `/` am Ende |

Dann: **Deploys** → **Clear cache and deploy site**

---

## Checkliste „alles catched“

- [ ] Supabase: API-Keys kopiert
- [ ] Supabase: `DATABASE_URL` kopiert
- [ ] `backend/.env` auf Postgres umgestellt (nicht SQLite)
- [ ] `./scripts/migrate.sh` erfolgreich
- [ ] Render: alle Env-Vars + Deploy grün
- [ ] `/api/health` auf Render → ok
- [ ] Netlify: `VITE_API_BASE_URL` = Render-URL + Redeploy
- [ ] https://leadfactory.example → Leads laden

---

## Was ich nicht für dich klicken kann

Supabase/Render/Netlify-Logins sind nur in **deinem** Browser.  
Sobald du `DATABASE_URL` + `SUPABASE_SERVICE_ROLE_KEY` in `backend/.env` hast, kannst du im Terminal sagen „migrate“ – oder `./scripts/check_setup.py` laufen lassen.
