/** Anzeige-Labels für Lead-Quellen (UI-Branding, nicht technische Keys). */

export const LEAD_SOURCE_LABELS: Record<string, string> = {
  impressum: 'Impressum',
  google_places: 'Discover',
  csv_import: 'Import',
  linkedin_export: 'LinkedIn Export',
  manual: 'Manuell',
}

export function leadSourceLabel(source: string): string {
  return LEAD_SOURCE_LABELS[source] ?? source.replace(/_/g, ' ')
}
