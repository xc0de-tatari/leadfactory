export interface ScraperField {
  key: string
  label: string
  description: string
  category?: string
  recommended?: boolean
  source?: string
}

export interface ScraperPreset {
  label: string
  description: string
  fields: string[]
}

export interface ScraperCapabilities {
  google_places_always: ScraperField[]
  impressum_fields: ScraperField[]
  presets: Record<string, ScraperPreset>
}

export const CATEGORY_LABELS: Record<string, string> = {
  kontakt: 'Kontakt',
  unternehmen: 'Unternehmen',
  adresse: 'Adresse',
  rechtlich: 'Rechtliches',
  meta: 'Meta',
}

/** Impressum-Feld E-Mail – immer Teil des kombinierten Discover-Laufs */
export const EMAIL_ENRICH_FIELD = 'email'

export const DEFAULT_ENRICH_FIELDS = [
  EMAIL_ENRICH_FIELD, 'phone', 'company_name', 'legal_form', 'geschaeftsfuehrer',
  'street', 'postal_code', 'city', 'bundesland',
  'handelsregister_number', 'ust_id', 'impressum_url',
]

/** E-Mail ist Pflicht; weitere Felder optional */
export function buildEnrichFields(selected: string[]): string[] {
  const keys = new Set(selected)
  keys.add(EMAIL_ENRICH_FIELD)
  return [...keys]
}

export const INDUSTRY_SUGGESTIONS = [
  'Logistik & Transport', 'Luftfracht', 'Spedition', 'Software & IT',
  'Maschinenbau', 'Unternehmensberatung', 'Marketing & Werbung',
  'Bau & Handwerk', 'Gesundheitswesen', 'Finanzdienstleistungen',
  'Immobilien', 'Gastronomie & Hotellerie', 'E-Commerce', 'Automotive',
]

export const CITY_SUGGESTIONS = [
  'Frankfurt am Main', 'München', 'Berlin', 'Hamburg', 'Köln', 'Stuttgart',
  'Düsseldorf', 'Kelsterbach', 'Hanau', 'Offenbach', 'Mainz', 'Wiesbaden',
  'Leipzig', 'Dresden', 'Hannover', 'Nürnberg',
]

export interface CollectConfig {
  queries?: string[]
  query: string
  location: string
  max_results: number
  deep_search: boolean
  radius_km: number
  enrich_impressum: boolean
  enrich_fields: string[]
  with_email: boolean
  use_playwright: boolean
  tags: string[]
  /** Optionaler Ordner in der App — Leads aus diesem Lauf landen dort nach Abschluss. */
  group_name?: string
}
