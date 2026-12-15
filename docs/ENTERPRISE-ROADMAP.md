# LeadFactory Enterprise — Roadmap

> **Ziel:** Mittelstand & Enterprise — Lead-Discovery, Cold/Warm-Outreach, Sales Execution in einem System.  
> **Prinzip:** Eins nach dem anderen, jede Phase produktionsreif.

---

## Phase E1 — Foundation ✅

> Abgeschlossen: strukturierte Fehler, Audit-Log (API + UI), RBAC-Hooks, Toasts, JWT-Vorbereitung, DB-Migration `0012`.

## Phase E1 — Details (Referenz)

| # | Baustein | Status |
|---|----------|--------|
| E1.1 | Strukturierte API-Fehler + Request-ID | ✅ |
| E1.2 | Audit-Log (wer, was, wann) | ✅ |
| E1.3 | RBAC-Hooks (Owner/Admin/Member) | ✅ |
| E1.4 | Enterprise-Toasts (global) | ✅ |
| E1.5 | DB-Indizes Lead-Performance | ✅ |
| E1.6 | JWT-Auth-Vorbereitung Frontend | ✅ |

## Phase E2 — Identity & Team ✅

> Login, Team-API, Einstellungen → Team. Siehe `ENTERPRISE-AUTH.md`.

| # | Baustein | Status |
|---|----------|--------|
| E2.1 | Supabase Login UI + Session | ✅ |
| E2.2 | `TENANT_AUTH_MODE=jwt` (konfigurierbar) | ✅ |
| E2.3 | Team-Verwaltung (Einladen, Rollen) | ✅ |
| E2.4 | SSO/SAML (Enterprise Add-on) | Backlog |

## Phase E3 — Compliance & Trust

| # | Baustein |
|---|----------|
| E3.1 | Audit-Log UI in Settings | ✅ |
| E3.2 | DSGVO-Export / Löschkonzept dokumentiert |
| E3.3 | Datenverarbeitungs-Protokoll pro Aktion |
| E3.4 | Rate-Limits & Abuse-Schutz |

## Phase E4 — Scale & Reliability

| # | Baustein |
|---|----------|
| E4.1 | pg_trgm / Volltext-Suche |
| E4.2 | Async Export-Jobs |
| E4.3 | Job-Queue (Redis) für Discover |
| E4.4 | Horizontale Skalierung API |

## Phase E5 — Revenue Intelligence

| # | Baustein |
|---|----------|
| E5.1 | Hunter.io Integration |
| E5.2 | Apollo.io Integration |
| E5.3 | Handelsregister |
| E5.4 | KI-Assistent (Entwürfe, Scoring) |

---

## Architektur-Prinzipien Enterprise

1. **Tenant-Isolation** — jede Query mit `tenant_id`
2. **Nachvollziehbarkeit** — Audit bei Löschen, Export, Settings, Kampagnen
3. **Klare Fehler** — `{ error, code, message, request_id }`
4. **Rollen** — destructive Ops nur Admin/Owner
5. **Keine stillen Fehler** — UI-Toasts + Banner

Siehe `V1.0-BACKLOG.md` für Features nach v1.0.
