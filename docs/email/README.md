# LeadFactory — E-Mail-Vorlagen (Phase 1)

Hochwertige, dunkle Brand-Mails im LeadFactory-Stil (Teal-Akzent, Logo, **Du**-Ansprache, Vorname).

## Dateien

| Datei | Zweck |
|-------|--------|
| [welcome-subscriber.html](./welcome-subscriber.html) | Willkommen nach Workspace-Erstellung |
| [welcome-subscriber.txt](./welcome-subscriber.txt) | Plain-Text-Variante |

### Platzhalter

| Platzhalter | Beispiel |
|-------------|----------|
| `{{first_name}}` | Max |
| `{{company_name}}` | Dispohub |
| `{{app_url}}` | https://leadfactory.example |

## Vorschau im Browser

```bash
open docs/email/welcome-subscriber.html
```

Platzhalter vor dem Öffnen ersetzen (Suchen & Ersetzen) oder Backend-Versand nutzen (ersetzt automatisch).

## Supabase (Bestätigungs-Mail)

**Authentication → Email Templates → Confirm signup**

- Subject: `{{first_name}}, bestätige deinen Zugang zu LeadFactory`
- Body: HTML aus `welcome-subscriber.html` verkürzen oder Supabase-Standard mit Link `{{ .ConfirmationURL }}` kombinieren.

Supabase-Variablen: `{{ .Email }}`, `{{ .ConfirmationURL }}`, `{{ .Data.full_name }}` (aus `user_metadata`).

## Resend (automatischer Versand aus dem Backend)

Wenn `RESEND_API_KEY` und `WELCOME_EMAIL_FROM` gesetzt sind, sendet das Backend nach **Workspace-Registrierung** die Willkommens-Mail automatisch.

```env
WELCOME_EMAIL_FROM=LeadFactory <hello@deine-verifizierte-domain.de>
WELCOME_EMAIL_ENABLED=true
```

`hello@…` muss zu einer in Resend **verifizierten** Domain gehören.

## Copy & Voice

Siehe [../COPY-VOICE.md](../COPY-VOICE.md) für Tonalität in App und Mails.
