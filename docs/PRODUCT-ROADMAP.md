# LeadFactory — Produkt- & Technik-Roadmap

> **Status:** Lebendes Planungsdokument (Stand: Juni 2025)  
> **Zweck:** Zentrale Referenz für alle weiteren Features — Architektur, Phasen, Abhängigkeiten.  
> Bei jeder größeren Implementierung zuerst hier prüfen, ob die Änderung zur Phase passt.

**v1.0 Release:** Siehe `docs/V1.0-AUDIT.md` (Audit + QA) und `docs/V1.0-BACKLOG.md` (Hunter, Apollo, KI, Handelsregister, …).

---

## Vision (kurz)

LeadFactory ist eine **B2B Lead Intelligence + Sales Execution** Plattform mit zwei Lead-Kanälen:

| Kanal | Name in der UI | Technische Quelle(n) heute |
|-------|----------------|----------------------------|
| **Google Business Leads** | Maps/Places-basiert | `google_places` + Impressum-Anreicherung |
| **Direct Leads** | Domains/Listen ohne Maps | `impressum_scan`, `csv_import`, `manual` |

Darauf aufbauend: **Sales Hub** (Pipeline + Historie), **Internationalisierung** (Market Profiles), **E-Mail-Outreach** (Sequenzen, Absender-Pool, Ansprechpartner-E-Mails).

---

## Phasen-Übersicht

```mermaid
flowchart TB
  P1[Phase 1: Leads Performance + Kanal-Trennung]
  P2[Phase 2: Sales Hub komplett]
  P3[Phase 3: Internationalisierung]
  P4[Phase 4: E-Mail + Ansprechpartner + Accounts]
  P1 --> P2 --> P3 --> P4
```

| Phase | Fokus | Grober Aufwand |
|-------|--------|----------------|
| **1** | Suche/Export schnell & zuverlässig; Google Business vs. Direct in der UI | ~2–4 Wochen |
| **2** | Sales Hub „perfekt“: Timeline, Anrufe, Follow-ups, durchgängiger Lead-Flow | ~2–3 Wochen |
| **3** | Weltweit über **Market Profiles** (nicht 195 Einzel-Configs) | ~3–6 Wochen (DE + 1–2 Märkte) |
| **4** | E-Mail-Sequenzen, Domain/DNS, Absender-Pool, **Personen-E-Mails** anreichern | ~6–12 Wochen (MVP → ausgebaut) |

**Reihenfolge ist bewusst:** Erst Daten schnell nutzbar → dann Vertrieb im Alltag → dann Märkte → dann Versand & Enrichment.

---

## Phase 1 — Leads schneller & Kanäle klar

### Ziele

- Suche fühlt sich **sofort** an (kein „hängen“ bei großen Listen).
- Export mit **allen Filtern**, große Mengen ohne Timeout/RAM-Spike.
- UI-Trennung: **Google Business** | **Direct** (eigener Collect-Flow für Domains/CSV).

### Ist-Zustand (technisch)

- Suche: `ILIKE` über mehrere Spalten, Pagination max. 500.
- Export: bis 10.000 Leads in RAM; API `POST /api/leads/export/csv`, Frontend nutzt teils `GET` via `window.open` → prüfen/fixen.
- `country` im Model, UI noch DE-zentriert (Bundesland, PLZ).

### Soll-Architektur

1. **DB:** Full-Text Search oder `pg_trgm`; Composite-Indizes `(tenant_id, lead_score)`, häufige Filter.
2. **Export:** Streaming-CSV oder Async-Job + Download-Link; Filter-Schema 1:1 mit Listen-API.
3. **Frontend:** Debounced Search, virtualisierte Tabelle, Export-Status.
4. **Kanal-Modell:**
   - `lead_channel`: `google_business` | `direct` (Mapping auf bestehende `DataSource`).
   - Direct Wizard: Domain-Liste / CSV → `impressum_scan` Job.

### Akzeptanzkriterien Phase 1

- [ ] 50k+ Leads: Suche &lt; 500 ms (typisch, indexed).
- [x] Export streaming + GET; alle Filter via Query.
- [x] Zwei Tabs/Flows in Collect + Filter in Lead-Liste nach Kanal.
- [x] Export-Endpunkt und Frontend (fetch + Blob-Download).

---

## Phase 2 — Sales Hub komplett (Flow & Architektur)

### Ziele

Ein **durchgängiger Vertriebs-Flow** pro Lead — nicht nur Pipeline-Karten, sondern echte **Historie** und **nächste Aktion**.

### Ist-Zustand

- Pipeline (Stages, Drag & Drop)
- Tasks + Subtasks
- Termine (Kalender)
- **Fehlt:** Anruf-Protokoll, Activity Timeline, automatische Follow-up-Kette, Verknüpfung Lead-Detail ↔ Sales Hub

### Soll-Architektur

```mermaid
flowchart LR
  subgraph Lead
    L[Lead Detail]
  end
  subgraph Sales
    P[Pipeline Stage]
    T[Tasks]
    C[Calls]
    A[Appointments]
    N[Notes]
    E[Emails sent - Phase 4]
  end
  subgraph Core
    TL[sales_activities Timeline]
  end
  L --> TL
  P --> TL
  T --> TL
  C --> TL
  A --> TL
  N --> TL
  E --> TL
```

#### Neue / erweiterte Datenmodelle

| Tabelle | Zweck |
|---------|--------|
| `sales_activities` | Einheitliche Timeline: `type`, `lead_id`, `occurred_at`, `payload` (JSON), optional `created_by` |
| `sales_calls` (oder als Activity-Typ) | Dauer, Ergebnis (erreicht/VM/kein Interesse), Rückruf-Datum, Notiz |

Activity-Typen (enum): `call`, `email`, `note`, `task_created`, `task_completed`, `appointment`, `stage_changed`, `lead_updated`.

#### API & UX

- `GET /api/leads/{id}/timeline` — chronologisch, paginiert.
- Lead-Detail-Panel: Timeline + Quick Actions („Anruf“, „Follow-up in 3 Tagen“, „Notiz“).
- Sales Hub: Views „Heute anrufen“, „Überfällige Follow-ups“, Filter nach Lead/Kanal.
- Pipeline-Stage-Wechsel → Activity-Eintrag automatisch.

#### Flow-Prinzipien (Architektur-Entscheidungen)

1. **Single source of truth:** Jede Nutzeraktion erzeugt eine `sales_activity` (auch wenn Detail in `sales_tasks` / `sales_calls` liegt).
2. **Lead bleibt Zentrum:** Pipeline, Tasks und Timeline referenzieren immer `lead_id` + Tenant über `leads.tenant_id`.
3. **Kein doppeltes Laden:** Sales Hub lädt Pipeline; Lead-Detail lädt Timeline + Lead — geteilte API-Clients, Cache-Invalidierung nach Mutation.
4. **Follow-up-Regeln (MVP):** Task mit `due_at` + Typ `call`/`email`; später optional Automatisierung (Phase 4).

### Akzeptanzkriterien Phase 2

- [x] Pro Lead chronologische Historie (`sales_activities` + Lead-Detail).
- [x] Anruf aus Sales Hub Pipeline-Slideover.
- [x] Stage-Wechsel, Task erstellt/erledigt, Termin → Activity-Log.
- [x] Sales Hub und Lead-Liste teilen dieselben Lead-IDs.

---

## Phase 3 — Internationalisierung

### Prinzip

**Ein Kern-System, mehrere Market Profiles** — nicht pro Land komplett neu bauen.

| Komponente | Global? | Pro Markt konfigurieren |
|------------|---------|-------------------------|
| Google Places | Ja | Geocoding-Suffix, `region` bias |
| Deep Search Synonyme | Konzept ja | JSON-Packs (Branche → Suchbegriffe) |
| Website/Legal-Parser | Teilweise | Pfade: `/impressum` vs `/legal` vs `/imprint` |
| Rechtstext / DSGVO-Template | Nein | `gdpr_legal_basis` pro `market_profile` |
| UI-Filter | Ja | `bundesland` vs `state` vs `region` Labels |

### `market_profile` (Vorschlag)

```yaml
id: de
geocoding_suffix: "Deutschland"
places_region: de
deep_search_synonyms: industry_synonyms_de.json
legal_paths: [impressum, imprint, legal-notice]
phone_patterns: [+49, 0...]
compliance_template: "Art. 6 Abs. 1 lit. f DSGVO – B2B"

id: us
geocoding_suffix: "United States"
places_region: us
legal_paths: [legal, privacy, terms]
# ...
```

### Rollout-Reihenfolge

1. **DE** (bestehend, refactor in Profile)
2. **DACH** (AT, CH — wenig Parser-Änderung)
3. **UK/US** (neue Legal-Page-Parser + Synonyme)

### Akzeptanzkriterien Phase 3

- [ ] Collect Wizard wählt Markt/Profil.
- [ ] Geocoding ohne hardcoded `", Deutschland"` im Code-Pfad.
- [ ] Mindestens ein zweites Land produktiv durchsuchbar.

---

## Phase 4 — E-Mail, Domain, Accounts & Ansprechpartner-E-Mails

### 4a — Versand-Infrastruktur (du hast bereits eine Domain)

**Outlook / Microsoft 365 ist nicht zwingend.**

| Option | Wofür | Outlook nötig? |
|--------|--------|------------------|
| **Amazon SES / Postmark / Mailgun / Resend** | Transaktional + Outreach-Volumen | Nein — SMTP/API + DNS |
| **Google Workspace** | `name@deinedomain.de` Postfächer | Nein (Google, nicht Microsoft) |
| **Eigener Mailserver** | Volle Kontrolle | Nein, aber hoher Ops-Aufwand |

**Pflicht-DNS (pro Versand-Domain / Subdomain):**

- **SPF** — welche Server dürfen senden
- **DKIM** — kryptografische Signatur
- **DMARC** — Policy + Reporting
- Optional: dedizierte Subdomain `out.deinedomain.de` für Cold Outreach (schützt Hauptdomain)

**Realistische Zustellung:** „100 % Inbox“ gibt es nicht. Ziel: **95 %+ bei Warm-up**, bei Cold B2B eher **40–70 % Inbox** — mit Hygiene, Warm-up, Rotation.

### 4b — Ansprechpartner-E-Mails (GF, Marketing Manager, …)

**Das ist ein separates Problem vom Versand.**

| Was ihr heute habt | Was oft fehlt |
|--------------------|---------------|
| Impressum: häufig `info@`, `kontakt@`, `office@` | **Personen-E-Mail** `vorname.nachname@firma.de` |
| Google Places: Firmenname, Telefon, Website | Keine garantierte Personen-Rolle |

**Wie man Personen-E-Mails bekommt (Stufen):**

```mermaid
flowchart TD
  A[Lead mit Website + Firmenname]
  B[Impressum: GF-Name extrahieren]
  C[E-Mail-Muster erraten + verify]
  D[Enrichment-API]
  E[Manuell / LinkedIn Export]
  A --> B
  B --> C
  C --> D
  A --> D
  A --> E
```

| Stufe | Methode | Qualität | Aufwand in LeadFactory |
|-------|---------|----------|----------------------|
| **1** | GF aus Impressum (`geschaeftsfuehrer`) + **Pattern-Guessing** (`vorname.nachname@`, `v.nachname@`, `nachname@`) + SMTP/MX-Verify | Mittel | Mittel — ohne externe API |
| **2** | **Enrichment-API** (Hunter, Apollo, Snov, RocketReach, Dropcontact) | Hoch | API-Key + Job-Runner + `contact_email` Felder |
| **3** | LinkedIn CSV / Sales Navigator Export | Hoch (wenn vorhanden) | Bereits `linkedin_export` — UI als Direct-Kanal |
| **4** | Manuelle Pflege im Lead-Detail | 100 % korrekt | UI-Feld `contact_email`, Rolle `contact_role` |

**Empfehlung für LeadFactory:**

1. Datenmodell erweitern (falls noch nicht getrennt):
   - `email` — Firmen-/Hauptkontakt (Impressum)
   - `contact_email` — Person (optional)
   - `contact_name`, `contact_role` (GF, Marketing, …)
   - `email_confidence` / `email_source` (impressum, pattern, hunter, manual)
2. Job-Typ `enrich_contacts` nach Phase 1:
   - Input: Leads mit Website + ohne `contact_email`
   - Schritt A: Name aus Impressum
   - Schritt B: Pattern-Liste testen (rate-limited verify)
   - Schritt C: optional API-Provider (env-gesteuert)
3. UI: Badge „Personen-E-Mail“ vs „Firmen-E-Mail“; Filter `has_contact_email`

**Ist das einfach?**

- **Technisch einbinden:** ja, mittlerer Aufwand (2–4 Wochen mit einem API-Provider + Pattern-Fallback).
- **Ohne API nur Pattern:** unsicher, viele Bounces → schadet Domain-Reputation.
- **Rechtlich:** B2B mit berechtigtem Interesse + Opt-out; keine gekauften Spam-Listen; DNC-Status respektieren (`do_not_contact` existiert bereits).

### 4c — Accounts verknüpfen (Absender für Sequenzen)

**„Accounts“ = zwei Arten:**

| Account-Typ | Zweck | Verknüpfung |
|-------------|--------|-------------|
| **Sending Account** | Von wem die Kampagne sendet (`sales@out.domain.de`) | SMTP/OAuth/API in `email_senders` Tabelle |
| **Contact Target** | An wen gesendet wird (GF/Marketing) | Felder am `Lead`, nicht „Login“ |

Sending Accounts **ohne Outlook:**

```text
email_senders
  - id, tenant_id
  - from_email, from_name
  - provider: ses | postmark | smtp
  - credentials_ref (encrypted env / vault)
  - daily_limit, warmup_status
  - domain_id (FK → sending_domains mit SPF/DKIM status)
```

Sequenz-Engine (Phase 4 MVP):

- Kampagne → Segment (Lead-Filter)
- Schritte: Delay, Uhrzeit-Fenster, max Mails/Tag **pro Sender**
- Rotation über N Sender
- Stop bei: Reply (später), Bounce, `do_not_contact`

### Akzeptanzkriterien Phase 4

- [x] Anrede-Engine (`{{anrede_komma}}`) — Herr / Frau / Damen und Herren, Unit-Tests.
- [x] Outreach-UI: Sequenz-Editor, Live-Vorschau, Multi-Sender, Aktivieren/Pausieren.
- [x] Outbox + Dispatcher (dry_run / SES), Tageslimits Kampagne + Sender.
- [ ] Mindestens eine Versand-Domain mit SPF/DKIM/DMARC (von dir).
- [ ] `EMAIL_DISPATCH_MODE=ses` + AWS Keys in Produktion.
- [ ] `enrich_contacts` Job für Personen-E-Mails (Hunter/Apollo optional).

---

## Querschnitt: Architektur-Leitplanken

1. **Multi-Tenant:** Alles über `tenant_id` (siehe `docs/MULTI-TENANT.md`).
2. **Jobs:** Lange Tasks (`google_places`, `impressum_scan`, `bulk_enrich`, künftig `export`, `enrich_contacts`, `email_sequence`) über `scrape_jobs` / Worker.
3. **Keine Secrets im Repo:** API-Keys (Google, Hunter, SES) nur in `.env` / Hosting-Env.
4. **Compliance:** `gdpr_legal_basis`, `do_not_contact`, Opt-out in Phase 4 Pflicht.

---

## Abhängigkeiten & Risiken

| Risiko | Mitigation |
|--------|------------|
| Große Exporte crashen API | Streaming + Async Job (Phase 1) |
| Cold Mail verbrennt Domain | Subdomain + Warm-up + Limits |
| Personen-E-Mail falsch → Bounce | Verify + confidence + API |
| International: falsche Legal-Seiten | Market Profile + Tests pro Land |
| Scope Creep E-Mail = Lemlist-Nachbau | MVP: Sequenz + SES; erweitern iterativ |

---

## Nächste konkrete Implementierungsschritte

Wenn Entwicklung startet, in dieser Reihenfolge:

1. Export-API + Frontend fix; DB-Indizes / FTS für Suche.
2. `lead_channel` + Direct Collect UI.
3. `sales_activities` + Timeline API + Sales Hub UX.
4. `market_profile` + DE-Extraktion aus Hardcodes.
5. `email_senders` + DNS-Checkliste + SES Test.
6. `enrich_contacts` + optional Hunter/Apollo API.

---

## Offene Produktentscheidungen

| Frage | Optionen | Empfehlung |
|-------|----------|------------|
| Enrichment-API | Hunter vs Apollo vs Snov | Apollo oder Hunter für DE B2B; env-schaltbar |
| E-Mail MVP | Native SES vs Lemlist-API | SES native für „alles in einer App“ |
| Zweites Land nach DE | AT/CH vs UK vs US | DACH zuerst (weniger Parser-Arbeit) |
| Tagesvolumen Outreach | ? | Vom User klären — bestimmt Sender-Anzahl |

---

## Referenz: Aktueller Code-Stand

| Bereich | Pfad / Hinweis |
|---------|----------------|
| Lead-Filter & Export | `backend/app/services/lead_service.py`, `backend/app/api/routes.py` |
| Google + Deep Search | `backend/app/scrapers/google_places.py` |
| Impressum (DE) | `backend/app/scrapers/impressum.py` |
| Geocoding DE-hardcoded | `backend/app/scrapers/geocoding.py` |
| Sales (ohne Timeline) | `backend/app/api/sales.py`, `frontend/src/components/SalesHub.tsx` |
| Data Sources | `backend/app/models/lead.py` → `DataSource` enum |

---

*Dieses Dokument bei jeder abgeschlossenen Phase aktualisieren (Checkboxen, Datum, Abweichungen).*
