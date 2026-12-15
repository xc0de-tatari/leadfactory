# Supabase Setup – LeadFactory

**Projekt-URL:** https://your-project-ref.supabase.co  
**Project Ref:** `your-project-ref`

---

## 1. Werte aus dem Supabase Dashboard holen

| Variable | Wo im Dashboard |
|----------|-----------------|
| `SUPABASE_URL` | Settings → API → **Project URL** → `https://your-project-ref.supabase.co` |
| `SUPABASE_ANON_KEY` | Settings → API → **anon** `public` |
| `SUPABASE_SERVICE_ROLE_KEY` | Settings → API → **service_role** (geheim, nur Backend/Server) |
| `DATABASE_URL` | Settings → Database → **Connection string** → **URI** → Modus **Transaction** (Port **6543**, Pooler) |

Passwort für `DATABASE_URL`: beim Projekt-Setup gesetzt oder unter Database → **Reset database password**.

**Beispiel** `DATABASE_URL` (Platzhalter `[PASSWORD]`):

```env
DATABASE_URL=postgresql://postgres.your-project-ref:[PASSWORD]@aws-0-eu-central-1.pooler.supabase.com:6543/postgres
```

Region kann abweichen (z. B. `eu-central-1`) – exakte URI aus dem Dashboard kopieren.

---

## 1b. E-Mail-Bestätigung & Redirect-URLs

**Authentication** → **URL Configuration**:

| Feld | Wert |
|------|------|
| **Site URL** | `https://leadfactory.example` (deine Netlify-Domain — **nicht** localhost) |
| **Redirect URLs** | `https://leadfactory.example/**`, `https://www.leadfactory.example/**`, `http://localhost:5173/**` |

Wenn die Site URL noch `http://localhost:5173` ist, führt der Bestätigungs-Link nach Sign-up dorthin → „localhost kann nicht erreicht werden“.

Nach Code-Fix: unter „Bestätigung ausstehend“ **Erneut senden** — alte Mails behalten den alten Link.

**Render (Backend)** — für `/api/auth/bootstrap` zusätzlich prüfen:

- `SUPABASE_ANON_KEY` = gleicher anon key wie Netlify (nicht leer)
- `SUPABASE_URL` = `https://your-project-ref.supabase.co`

Optional Netlify: `VITE_APP_URL` = exakt deine Domain (mit `www`, falls du nur www nutzt).

---

## 1c. „email rate limit exceeded“ bei Registrierung

**Kein Render-/App-Bug.** Supabase blockiert zu viele Auth-Mails (Standard-SMTP: sehr niedrig, oft **~2 pro Stunde**). Beim Testen mit vielen Sign-ups / „Erneut senden“ ist das schnell voll.

### Sofort (ein Weg reicht)

| Option | Wo |
|--------|-----|
| **A – Schnelltest** | **Authentication → Providers → Email** → **Confirm email** **aus** → speichern → neu registrieren (ohne Bestätigungs-Mail, Workspace direkt) |
| **B – Warten** | ~1 Stunde, dann erneut registrieren |
| **C – User manuell** | **Authentication → Users → Add user** (E-Mail + Passwort), Metadata optional `company_name` → auf der Seite **Anmelden** |

### Dauerhaft (Production)

1. **Authentication → SMTP Settings** → Custom SMTP (z. B. **Resend**: `smtp.resend.com`, Port `465`, User `resend`, Passwort = Resend API Key, Absender = verifizierte Domain)
2. **Authentication → Rate Limits** → **Rate limit for sending emails** erhöhen (z. B. 30–100/h)

---

## 2. Wo welche Environment Variables setzen

### Lokal (`backend/.env`)

```env
SUPABASE_URL=https://your-project-ref.supabase.co
SUPABASE_ANON_KEY=eyJ...
SUPABASE_SERVICE_ROLE_KEY=eyJ...
DATABASE_URL=postgresql://postgres.your-project-ref:[PASSWORD]@....pooler.supabase.com:6543/postgres

GOOGLE_PLACES_API_KEY=...
RUN_MIGRATIONS_ON_STARTUP=false
```

Dann:

```bash
cd backend
source venv/bin/activate
pip install -r requirements.txt
./scripts/migrate.sh          # einmalig: Tabellen anlegen
uvicorn app.main:app --reload --port 8000
```

### Render / Railway / Fly (Backend API)

| Key | Wert |
|-----|------|
| `DATABASE_URL` | Supabase URI (Transaction pooler, Port 6543) |
| `SUPABASE_URL` | `https://your-project-ref.supabase.co` |
| `SUPABASE_SERVICE_ROLE_KEY` | service_role key |
| `GOOGLE_PLACES_API_KEY` | Google API Key |
| `RUN_MIGRATIONS_ON_STARTUP` | `true` (optional beim ersten Deploy) |

Start-Command unverändert: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`

### Netlify (nur Frontend)

| Key | Wert |
|-----|------|
| `VITE_API_BASE_URL` | URL deines Backends, z. B. `https://lead-factory-api.onrender.com` |

**Nicht** auf Netlify: `DATABASE_URL` oder Supabase Keys (Frontend spricht nur mit deiner API).

---

## 3. Migrationen

### Alembic (empfohlen für dieses Repo)

```bash
cd backend
./scripts/migrate.sh
# oder: alembic upgrade head
```

Neue Migration nach Model-Änderung:

```bash
alembic revision --autogenerate -m "beschreibung"
alembic upgrade head
```

### Supabase CLI (optional, für SQL im Dashboard)

```bash
supabase login
supabase link --project-ref your-project-ref
```

App-Schema wird über **Alembic** gepflegt; Supabase CLI nutzt du später z. B. für RLS, Auth und Edge Functions.

---

## 4. Checkliste

- [ ] `DATABASE_URL` in `backend/.env` (mit echtem Passwort)
- [ ] `./scripts/migrate.sh` erfolgreich
- [ ] Backend startet, `GET /api/health` → `ok`
- [ ] Render/Backend deployed mit gleichen Env-Vars
- [ ] Netlify `VITE_API_BASE_URL` = Backend-URL → Redeploy

---

## 5. Multi-Tenant

Implementiert – siehe [MULTI-TENANT.md](./MULTI-TENANT.md).  
RLS-SQL: `supabase/migrations/20250604000002_multitenant_rls.sql`
