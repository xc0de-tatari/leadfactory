# Production Deploy — Schritt für Schritt

Alles Vorbereitete im Repo:

- `render.yaml` — alle Env-**Keys** für Render (Secrets: `sync: false`)
- `netlify.toml` — Build für Frontend
- `backend/scripts/print_deploy_env.py` — Copy-Paste-Datei aus deiner lokalen `.env`

## 0. Copy-Paste-Datei erzeugen (lokal)

```bash
cd backend
source venv/bin/activate
python scripts/print_deploy_env.py
```

Öffne **`backend/DEPLOY-ENV-COPYPASTE.txt`** — dort stehen alle Key=Wert-Zeilen für Render und Netlify (gitignored).

Nach dem ersten Render-Deploy:

```bash
RENDER_SERVICE_URL=https://DEINE-ECHTE-URL.onrender.com python scripts/print_deploy_env.py
```

Dann Netlify `VITE_API_BASE_URL` aus der neuen Datei übernehmen.

---

## 1. Git push (= Deploy)

Siehe **`docs/PUSH-DEPLOY.md`**.

```bash
git push origin main
```

- **Render:** baut Backend, startet mit `RUN_MIGRATIONS_ON_STARTUP=true` (`render.yaml`)
- **Netlify:** baut Frontend mit `frontend/.env.production` (API-URL + Supabase)

---

## 2. Render (Backend) — einmalig

1. Repo `xc0de-tatari/leadfactory` verbunden, Auto-Deploy `main`
2. Secrets in **Environment** (aus `DEPLOY-ENV-COPYPASTE.txt`): `DATABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `RESEND_API_KEY`, …
3. `RUN_MIGRATIONS_ON_STARTUP` = **`true`** (steht in `render.yaml`; bei altem Service einmal im Dashboard setzen oder Blueprint syncen)
4. Health: `https://lead-factory.onrender.com/api/health`

---

## 3. Netlify (Frontend)

`frontend/.env.production` ist im Repo — **keine** manuellen `VITE_*` in der UI nötig, sofern du nichts überschreiben willst.

Nach `git push` baut Netlify automatisch neu.

---

## 4. Resend Webhook

Resend → **Webhooks** → Add endpoint:

| Feld | Wert |
|------|------|
| URL | `https://DEINE-RENDER-URL.onrender.com/api/webhooks/resend/inbound` |
| Events | `email.received`, `domain.updated`, `domain.created` |
| Signing secret | → in Render als `RESEND_WEBHOOK_SECRET` |

---

## 5. Supabase (nur falls noch nicht erledigt)

- **Keine Edge Functions**
- Auth-User + `tenant_members` für Login: `docs/ENTERPRISE-AUTH.md`
- Optional RLS: `supabase/migrations/20250604000002_multitenant_rls.sql`

---

## 6. Smoke-Test

1. Netlify-URL → Login (JWT)
2. Home / Leads laden
3. Outreach → Domain-Status (Resend)
4. Test-Kampagne mit `EMAIL_DISPATCH_MODE=dry_run` auf Render, wenn Live-Versand unsicher

---

## Was du nicht auf Netlify setzt

`DATABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `RESEND_API_KEY`, `OPENAI_API_KEY` — nur Render.
