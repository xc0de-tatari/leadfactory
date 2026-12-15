/** Zielfelder für den Lead-Import (Mapping + API). */

export type LeadImportTargetField =
  | 'company_name'
  | 'contact_name'
  | 'phone'
  | 'email'
  | 'street'
  | 'city'
  | 'postal_code'

export const LEAD_IMPORT_FIELDS: {
  key: LeadImportTargetField
  label: string
  required?: boolean
}[] = [
  { key: 'company_name', label: 'Unternehmensname', required: true },
  { key: 'contact_name', label: 'Ansprechpartner' },
  { key: 'phone', label: 'Telefonnummer' },
  { key: 'email', label: 'E-Mail-Adresse' },
  { key: 'street', label: 'Straße' },
  { key: 'city', label: 'Stadt / Ort' },
  { key: 'postal_code', label: 'Postleitzahl' },
]

export const LEAD_IMPORT_STATUS_OPTIONS = [
  { value: 'new', label: 'Neu' },
  { value: 'qualified', label: 'Qualifiziert' },
  { value: 'contacted', label: 'Kontaktiert' },
  { value: 'waiting', label: 'Wartend' },
  { value: 'converted', label: 'Konvertiert' },
  { value: 'rejected', label: 'Abgelehnt' },
  { value: 'do_not_contact', label: 'Nicht kontaktieren' },
] as const

export type LeadImportDestination = 'all' | 'existing_group' | 'new_group'

export type LeadImportMappedRow = Record<LeadImportTargetField, string | null>

export interface LeadImportPreview {
  filename: string
  row_count: number
  columns: string[]
  sample_rows: Record<string, string | null>[]
  suggested_mapping: Record<string, string | null>
  /** Rohdaten inkl. Header — nur Browser, für Chunk-Import ohne Datei-Upload. */
  parsed_matrix?: string[][]
  /** Optional: Server-Staging nach /import/preview (UI nutzt Browser-Vorschau + Upload beim Start). */
  staging_token?: string
}

export interface LeadImportResult {
  imported: number
  skipped: number
  duplicates_skipped: number
  invalid_email_skipped: number
  group_id?: number | null
  group_name?: string | null
  imported_lead_ids?: number[]
  group_deferred?: boolean
}

export interface LeadImportSummaryView {
  title: string
  lines: string[]
  toast: string
  opensReview: boolean
}

/** Lesbare Import-Zusammenfassung (Toast + Abschluss-Screen). */
export function formatLeadImportSummary(
  result: Pick<
    LeadImportResult,
    'imported' | 'skipped' | 'duplicates_skipped' | 'invalid_email_skipped'
  > & { group_name?: string | null },
  options?: { postImportReview?: boolean; groupLabel?: string | null },
): LeadImportSummaryView {
  const fmt = (n: number) => n.toLocaleString('de-DE')
  const { imported, skipped, duplicates_skipped, invalid_email_skipped, group_name } = result
  const groupLabel = options?.groupLabel ?? group_name ?? null
  const lines: string[] = []

  if (imported > 0) {
    const grp = groupLabel ? ` (Ziel: „${groupLabel}“)` : ''
    lines.push(`${fmt(imported)} neue Lead(s) in der Datenbank${grp}`)
  } else {
    lines.push('Keine neuen Leads angelegt')
  }
  if (duplicates_skipped > 0) {
    lines.push(
      `${fmt(duplicates_skipped)} bereits in der Datenbank — nicht erneut importiert (gleiche E-Mail, Website oder Firma+PLZ)`,
    )
  }
  if (skipped > 0) {
    lines.push(`${fmt(skipped)} Zeilen ohne Unternehmensname übersprungen`)
  }
  if (invalid_email_skipped > 0) {
    lines.push(
      `${fmt(invalid_email_skipped)} ungültige E-Mail-Adresse(n) — Lead trotzdem importiert, E-Mail leer`,
    )
  }

  let title: string
  if (imported === 0 && duplicates_skipped > 0) {
    title = 'Alles schon vorhanden'
  } else if (imported > 0) {
    title = 'Import erfolgreich'
  } else {
    title = 'Import abgeschlossen'
  }

  const opensReview = Boolean(options?.postImportReview && imported > 0)
  const toast = lines.join(' · ')

  return {
    title,
    lines,
    toast: opensReview ? `${toast} — Datenprüfung folgt.` : `${title}: ${toast}`,
    opensReview,
  }
}

/** Ergebnis aus abgeschlossenem lead_import-Job (job.config.import_result). */
export function leadImportResultFromJob(
  config: Record<string, unknown> | undefined,
): LeadImportResult | null {
  const raw = config?.import_result ?? config
  if (!raw || typeof raw !== 'object') return null
  const o = raw as Record<string, unknown>
  if (typeof o.imported !== 'number') return null
  const ids = o.imported_lead_ids
  return {
    imported: o.imported,
    skipped: typeof o.skipped === 'number' ? o.skipped : 0,
    duplicates_skipped: typeof o.duplicates_skipped === 'number' ? o.duplicates_skipped : 0,
    invalid_email_skipped:
      typeof o.invalid_email_skipped === 'number' ? o.invalid_email_skipped : 0,
    group_id: typeof o.group_id === 'number' ? o.group_id : null,
    group_name: typeof o.group_name === 'string' ? o.group_name : null,
    imported_lead_ids: Array.isArray(ids)
      ? ids.filter((x): x is number => typeof x === 'number')
      : [],
    group_deferred: Boolean(o.group_deferred),
  }
}

export type ImportReviewAction =
  | 'remove_duplicates_batch'
  | 'archive_without_email'
  | 'delete_without_email'

export interface ImportReviewTask {
  id: ImportReviewAction
  title: string
  description: string
  count: number
  severity: 'warning' | 'info'
}

export interface LeadImportAnalyzeResult {
  lead_count: number
  active_lead_ids: number[]
  without_email_ids: number[]
  duplicate_groups: number[][]
  duplicate_count: number
  tasks: ImportReviewTask[]
}

export interface LeadImportReviewContext {
  leadIds: number[]
  imported: number
  skipped: number
  duplicates_skipped: number
  invalid_email_skipped: number
  destination: LeadImportDestination
  groupId?: number
  groupName?: string
}

/** Plattform-Obergrenze (muss Backend outreach_max_sender_daily_limit entsprechen) */
export const OUTREACH_MAX_SENDER_DAILY = 150
