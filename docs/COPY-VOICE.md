# LeadFactory — Copy & Voice (Phase 1)

## Tonalität

- **Du**-Ansprache, direkt, respektvoll
- Kurze Sätze, starke Verben, wenig Buzzword-Suppe
- **Konkret** statt abstrakt („Gewartet bearbeiten“ statt „Pipeline optimieren“)
- Produktname: **LeadFactory** (ein Wort), KI-Feature: **KI-Joystick**

## Headline-Muster

| Element | Muster | Beispiel |
|---------|--------|----------|
| Kicker | `LeadFactory` · Bereich | `LeadFactory · Sales Hub` |
| Titel | Substantiv + | `Dein` **Home** |
| Akzent | Teal-Highlight | **Control Center** |

## E-Mails

- Immer **Vorname** (`{{first_name}}`)
- Eine klare **CTA**
- Max. 4 Feature-Kacheln
- Templates: [email/](./email/)

## App-Texte (Quellen)

| Bereich | Datei |
|---------|--------|
| Tour | `frontend/src/lib/onboarding.ts` |
| Login | `frontend/src/components/enterprise/AuthGateway.tsx` |
| Home | `frontend/src/components/home/HomeHub.tsx` |
| Joystick-Tasks | `backend/app/services/home_agent/task_registry.py` |
