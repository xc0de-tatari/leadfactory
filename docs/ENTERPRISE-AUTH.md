# Enterprise Auth & Team (Phase E2)

## Modi

| Modus | Backend `TENANT_AUTH_MODE` | Frontend `VITE_AUTH_MODE` | Nutzung |
|-------|---------------------------|---------------------------|---------|
| Entwicklung | `header` | (leer) | Lokal ohne Login |
| Enterprise | `jwt` | `jwt` | Produktion, mehrere Nutzer |

## JWT aktivieren

### Backend (`backend/.env`)

```env
TENANT_AUTH_MODE=jwt
SUPABASE_URL=https://your-project-ref.supabase.co
SUPABASE_ANON_KEY=...
SUPABASE_SERVICE_ROLE_KEY=...   # für Team-Einladungen
```

### Frontend (`frontend/.env`)

```env
VITE_AUTH_MODE=jwt
VITE_TENANT_SLUG=demo
VITE_SUPABASE_URL=https://your-project-ref.supabase.co
VITE_SUPABASE_ANON_KEY=...
VITE_API_BASE_URL=http://127.0.0.1:8000
```

## Owner einmalig anlegen (Skript)

```bash
cd backend && source venv/bin/activate
python scripts/setup_enterprise_owner.py --email deine@firma.de --password '...'
```

## Ersten Owner verknüpfen (manuell)

1. In Supabase Auth einen User anlegen (Dashboard oder Einladung).
2. `user_id` aus Supabase kopieren.
3. SQL (Beispiel Malenbeck):

```sql
INSERT INTO tenant_members (id, tenant_id, user_id, role, email, created_at)
SELECT gen_random_uuid(), t.id, 'DEINE-AUTH-USER-UUID'::uuid, 'owner', 'du@firma.de', NOW()
FROM tenants t WHERE t.slug = 'demo'
ON CONFLICT (tenant_id, user_id) DO NOTHING;
```

## Self-Service Registrierung (Sign-up)

Besucher der Domain sehen **Anmelden** und **Registrieren** (deutsch, vor der App).

1. **Registrieren:** Name, Firmenname, E-Mail, Passwort (min. 8 Zeichen, Buchstabe + Zahl)
2. Supabase legt den Auth-User an
3. Backend `POST /api/auth/register` erstellt einen **eigenen Mandanten** (Owner)
4. **Onboarding-Tour** startet automatisch auf Home (pro User)

**Supabase Dashboard** → Authentication → Providers → Email:

- **Confirm email** aus: sofortiger Login nach Registrierung (empfohlen für Tests)
- **Confirm email** an: Nutzer bestätigt per Link → danach „Workspace einrichten“ falls nötig

**URL Configuration** (wichtig für Bestätigungs-Mails):

- **Site URL:** deine Production-Domain (z. B. `https://leadfactory.example`), nicht `http://localhost:5173`
- **Redirect URLs:** Production-Domain + `http://localhost:5173/**` für lokal
- Details: `docs/SUPABASE.md`

Eingeladene Teammitglieder nutzen weiter **Anmelden** (kein neuer Mandant).

## Team einladen

**Einstellungen → Team → E-Mail + Rolle → Einladen**

- Bestehende Supabase-User werden dem Mandanten hinzugefügt.
- Neue User erhalten eine Supabase-Einladungs-Mail (Service Role erforderlich).

## API

| Endpoint | Beschreibung |
|----------|----------------|
| `GET /api/auth/config` | Auth-Modus + Supabase Keys (jwt) |
| `GET /api/auth/me` | User, Mandant, alle Mandanten |
| `GET /api/team/members` | Teamliste |
| `POST /api/team/members` | Einladen (Admin+) |
| `PATCH /api/team/members/{id}` | Rolle/Name |
| `DELETE /api/team/members/{id}` | Entfernen |

## Rollen

| Rolle | Rechte |
|-------|--------|
| `owner` | Alles inkl. Owner vergeben |
| `admin` | Team, Löschen, Export, Audit |
| `member` | Standard-Arbeit, keine Admin-Aktionen |
