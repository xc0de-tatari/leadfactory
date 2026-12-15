# Troubleshooting — Login, Localhost, Deploy

## Localhost: „hängt“ / „Backend nicht erreichbar“

**Ursache (häufigste):** Nur `npm run dev` läuft, **kein** API-Server auf Port **8000**.

Mit `VITE_AUTH_MODE=jwt` in `frontend/.env` ruft die App `/api/auth/bootstrap` auf — Vite leitet das an `localhost:8000` weiter. Ohne Backend: `ECONNREFUSED` und Login geht nicht.

**Fix (2 Terminals):**

```bash
# Terminal 1
cd backend && ./start-dev.sh

# Terminal 2
cd frontend && npm run dev
```

Browser: **http://localhost:5173** (nicht 5174). Danach **F5**.

**Alternative (ohne Login lokal):** In `frontend/.env` die Zeile `VITE_AUTH_MODE=jwt` auskommentieren/löschen und Backend `TENANT_AUTH_MODE=header` in `backend/.env` — dann Dev-Modus mit Mandanten-Header (siehe `frontend/.env.example`).

**Ein Terminal:** `./start.sh` im Repo-Root startet Backend + Frontend zusammen.

---

## Netlify: Build failed

| Fehler | Lösung |
|--------|--------|
| `TS6133` unused variable | `git pull` / neuesten `main` deployen (Fix in `AuthProvider.tsx`) |
| Secrets scan / Anon-Key | `VITE_SUPABASE_ANON_KEY` **nur** in Netlify UI setzen, nicht in `netlify.toml` committen |
| `npm run build` lokal | `cd frontend && npm run build` — muss grün sein vor Push |

**Checkliste Netlify UI (Site → Environment variables):**

- `VITE_SUPABASE_ANON_KEY` = Supabase → Settings → API → anon public
- `VITE_API_BASE_URL` = `https://lead-factory.onrender.com` (steht auch in `netlify.toml`)
- Production branch = `main`, Auto publish = On

---

## Render: „Child process died“ / Deploy hängt in Progress

**Symptom (Logs):** `Waiting for application startup` → nach ~5s `Child process […] died` (oft 2 Worker gleichzeitig).

**Ursache:** Render setzt `WEB_CONCURRENCY=2`; mehrere Uvicorn-Worker starten parallel, `RUN_MIGRATIONS_ON_STARTUP=true` + schwere Imports dauern länger als Uvicorns Worker-Healthcheck (~5s).

**Fix:** Siehe **[RENDER-FIX-EINMALIG.md](RENDER-FIX-EINMALIG.md)** — `render.yaml` allein reicht nicht; Start Command im Dashboard muss `bash scripts/render_start.sh` sein (ein Prozess, kein `--workers`).

---

## Render: `invalid interpolation syntax` / `%21` in Logs

**Ursache:** `DATABASE_URL` enthält `%` (z. B. URL-kodiertes `!` als `%21`). Alembic/ConfigParser interpretiert das falsch.

**Fix:** Neuesten `main` deployen (Patch in `alembic/env.py`). Passwort in Render **unverändert** lassen — `%21` ist korrekt.

---

## Login: „Serverfehler“ / fehlende Spalten (`plan_slug does not exist`)

**Symptom:** Nach Anmeldung 500, Hinweis auf Migrationen; Backend-Log: `column tenants.plan_slug does not exist`.

**Ursache:** Alembic über Supabase **Transaction-Pooler (Port 6543)** meldet „upgrade“ — DDL wird aber in der Transaktion zurückgerollt. `alembic_version` bleibt auf `20250604_0019`.

**Fix (lokal & einmalig pro DB):**

```bash
cd backend && ./scripts/migrate.sh
```

Das Skript nutzt automatisch **Session-Pooler Port 5432** (gleicher Host wie `DATABASE_URL`, nur Port 5432). Ab Commit mit AUTOCOMMIT-Fix in `alembic/env.py` bleiben Migrationen persistent.

Optional in `backend/.env`: `DATABASE_MIGRATION_URL` = Direct/Session-URI aus Supabase Dashboard (Connect → Session, Port 5432).

Danach Browser: **Erneut versuchen** oder neu anmelden.

---

## Render: Deploy failed / 502

**Health prüfen:** `https://lead-factory.onrender.com/api/health` → `"status":"ok"`, `"database_connected":true`

**Pflicht-Env in Render (nicht im Repo):**

- `DATABASE_URL` (Supabase Pooler, Port 6543)
- `SUPABASE_ANON_KEY`
- `SUPABASE_SERVICE_ROLE_KEY`
- `DEPLOY_ENV=production`
- `TENANT_AUTH_MODE=jwt`
- `RUN_MIGRATIONS_ON_STARTUP=true`

Root directory des Services: **`backend`** (nicht Repo-Root).

Nach fehlgeschlagenem Deploy: Render → Logs → oft Migration oder fehlendes Secret.

---

## Produktion: User können sich nicht einloggen

1. **Supabase → Authentication → URL configuration**
   - Site URL: `https://leadfactory.example`
   - Redirect URLs: `https://leadfactory.example/**`, `http://localhost:5173/**`

2. **E-Mail bestätigt?** Unbestätigte User können je nach Supabase-Einstellung nicht einloggen.

3. **Neuer User ohne Workspace:** Nach Login erscheint ggf. „Workspace anlegen“ — Firmenname aus Registrierung oder manuell eintragen.

4. **Bestehende Malenbeck-User:** Müssen in `tenant_members` mit ihrer Supabase-`user_id` verknüpft sein (Migration/Setup-Skript).

5. **Browser:** `https://leadfactory.example` nutzen (`www` leitet per 301 um).

**Schnelltest:** Health + Auth-Config:

```bash
curl -s https://lead-factory.onrender.com/api/health
curl -s https://lead-factory.onrender.com/api/auth/config
```

`auth_mode` muss `jwt` sein. Frontend-Bundle muss Supabase-URL enthalten (nach erfolgreichem Netlify-Build).

---

## Stand prüfen (Agent / du)

```bash
cd frontend && npm run build
curl -s https://lead-factory.onrender.com/api/health
curl -sI https://leadfactory.example/ | head -5
```
