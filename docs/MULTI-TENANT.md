# Multi-Tenant SaaS Architektur

LeadFactory nutzt **Row-Level Multi-Tenancy**: alle Mandanten teilen eine Postgres-DB (Supabase), Daten sind über `tenant_id` getrennt.

## Tabellen

| Tabelle | Zweck |
|---------|--------|
| `tenants` | Mandant (Slug, Name) |
| `tenant_members` | User ↔ Mandant (Supabase `auth.users.id`) |
| `leads` | `tenant_id` FK |
| `scrape_jobs` | `tenant_id` FK |
| `sales_*` | Isolation über `lead_id` → `leads.tenant_id` |

Standard-Mandant für Migration: **`demo`** (Malenbeck Handel).

## API

Jeder Request braucht den Header:

```http
X-Tenant-Slug: demo
```

Oder Backend-Env `DEFAULT_TENANT_SLUG=demo` (Fallback).

Modi (`TENANT_AUTH_MODE`):

- `header` – Entwicklung / interne Tools (aktuell)
- `jwt` – Supabase Access Token + Eintrag in `tenant_members`

## Skalierung (tausende Nutzer)

- **Ein Postgres-Cluster** mit Pooler (Supabase Transaction Mode, Port 6543)
- **Indizes**: `(tenant_id)`, `(tenant_id, created_at)`, `(tenant_id, lead_score)`
- **Render Pro**: schnelleres API-Backend, weniger Cold Starts
- **Supabase Pro**: mehr Connections, bessere DB-Performance
- Später: Read Replicas, Queue für Scraping-Jobs, CDN für Frontend

## Setup

```bash
cd backend
source venv/bin/activate
./scripts/migrate.sh                    # Alembic inkl. 0002_multitenant
python scripts/migrate_sqlite_to_tenant.py   # 953 Leads aus leadforge.db
```

RLS (optional, Supabase SQL Editor):

```bash
# Datei: supabase/migrations/20250604000002_multitenant_rls.sql
```

## Frontend

`.env` / Netlify:

```env
VITE_TENANT_SLUG=demo
```

## Neuer Mandant

```sql
INSERT INTO tenants (id, slug, name, created_at)
VALUES (gen_random_uuid(), 'kunde-xyz', 'Kunde XYZ', NOW());
```

Nach Supabase Auth:

```sql
INSERT INTO tenant_members (id, tenant_id, user_id, role, created_at)
VALUES (gen_random_uuid(), '<tenant-uuid>', '<auth-user-uuid>', 'owner', NOW());
```
