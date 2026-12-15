# Render Deploy – Build-Fehler vermeiden

## Fehler: `No such file or directory: requirements.txt`

**Ursache:** Render startet im **Repo-Root**, die App liegt in **`backend/`**.

## Fix im Render Dashboard

Web Service → **Settings** → **Build & Deploy**:

| Feld | Wert |
|------|------|
| **Root Directory** | `backend` |
| **Build Command** | `pip install --no-cache-dir -r requirements.txt && playwright install chromium` |
| **Start Command** | `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1` |

**Environment** → Variable hinzufügen:

| Key | Value |
|-----|------|
| `PYTHON_VERSION` | `3.11.9` |

Ohne `Root Directory = backend` sucht Render `requirements.txt` im falschen Ordner und nutzt ggf. Python 3.14 (inkompatibel).

## Environment (Production) – **alle Pflicht**

| Key | Value |
|-----|------|
| `DATABASE_URL` | **exakt** aus Supabase Connect (Transaction, Port 6543, Host z. B. `aws-1-eu-central-1`) |
| `SUPABASE_URL` | `https://your-project-ref.supabase.co` |
| `SUPABASE_SERVICE_ROLE_KEY` | von Supabase API |
| `GOOGLE_PLACES_API_KEY` | dein Key |
| `DEFAULT_TENANT_SLUG` | `demo` |
| `TENANT_AUTH_MODE` | `header` |
| `RUN_MIGRATIONS_ON_STARTUP` | `false` (Migrationen im **Build Command**, nicht beim Uvicorn-Start) |
| `WEB_CONCURRENCY` | `1` |
| `PYTHON_VERSION` | `3.11.9` |

**502 Bad Gateway** fast immer: App crasht beim Start → **Logs** (Render → Logs) öffnen. Typisch: `DATABASE_URL` fehlt, falsches Passwort, oder falscher Pooler-Host (`aws-0` statt `aws-1`).

Passwort mit `!` in der URL: ggf. URL-encoden (`!` → `%21`).

## Health Check (Render Settings)

| Feld | Wert |
|------|------|
| Health Check Path | `/api/health` |

Erwartung: `"database_connected": true` (GET oder HEAD — beides unterstützt).

## Alternative: Blueprint

**New → Blueprint** → Repo verbinden → `render.yaml` im Repo nutzt automatisch `rootDir: backend`.

## Test nach Deploy

`https://DEINE-SERVICE-URL.onrender.com/api/health`

Erwartung: `"status":"ok"`, `"database":"postgres"`, `"multi_tenant":true`
