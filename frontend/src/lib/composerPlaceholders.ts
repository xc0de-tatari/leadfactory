import type { EmailBodySections } from './emailTemplates'

export type ComposerBlock = keyof EmailBodySections | 'subject'

export type ComposerPlaceholder = {
  key: string
  label: string
  hint: string
}

/**
 * Alle Outreach-Platzhalter (sync mit backend/app/services/email_merge.py).
 * Snippets = Platzhalter — in jedem Block dieselbe Auswahl.
 */
export const ALL_COMPOSER_PLACEHOLDERS: ComposerPlaceholder[] = [
  {
    key: 'anrede_komma',
    label: 'Anrede mit Komma',
    hint: 'Sehr geehrter Herr …, / Sehr geehrte Frau …, / Damen und Herren,',
  },
  {
    key: 'anrede',
    label: 'Anrede (ohne Komma)',
    hint: 'Wie oben, ohne Komma — z. B. vor „und Damen und Herren“',
  },
  { key: 'vorname', label: 'Vorname', hint: 'Ansprechpartner Vorname' },
  { key: 'nachname', label: 'Nachname', hint: 'Ansprechpartner Nachname' },
  {
    key: 'geschlecht',
    label: 'Geschlecht',
    hint: 'male / female / unknown — für bedingte Texte',
  },
  {
    key: 'firma',
    label: 'Firmenname',
    hint: 'z. B. „Sehr geehrtes Team von {{firma}}“',
  },
  { key: 'stadt', label: 'Stadt', hint: '' },
  { key: 'bundesland', label: 'Bundesland', hint: '' },
  { key: 'geschaeftsfuehrer', label: 'Geschäftsführer', hint: 'Rohfeld aus Impressum' },
  { key: 'email', label: 'E-Mail', hint: 'Kontakt-E-Mail des Leads' },
  { key: 'telefon', label: 'Telefon', hint: '' },
  { key: 'website', label: 'Website', hint: '' },
  {
    key: 'absender_name',
    label: 'Absender-Name',
    hint: 'Anzeigename des versendenden Accounts, z. B. Hans Meier',
  },
  {
    key: 'absender_email',
    label: 'Absender-E-Mail',
    hint: 'E-Mail-Adresse des versendenden Accounts',
  },
]

/** Jeder Block (Betreff, Anrede, Nachricht, Signatur) — volle Platzhalter-Liste. */
export function placeholdersForBlock(_block: ComposerBlock): ComposerPlaceholder[] {
  return ALL_COMPOSER_PLACEHOLDERS
}

export function placeholderToken(key: string): string {
  return `{{${key}}}`
}
