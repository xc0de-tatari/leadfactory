import { Job } from './api'
import { formatLeadImportSummary } from './leadImport'

/** Typische Impressum-Trefferquote (Orientierung für Nutzer, kein Garantie). */
export const EMAIL_YIELD_RATE = 0.32
const EMAIL_YIELD_MIN = 0.22
const EMAIL_YIELD_MAX = 0.42

export interface EmailEstimate {
  companies: number
  emailsMin: number
  emailsMax: number
  emailsTypical: number
}

export function estimateEmailYield(maxCompanies: number): EmailEstimate {
  const companies = Math.max(1, maxCompanies)
  return {
    companies,
    emailsMin: Math.max(1, Math.round(companies * EMAIL_YIELD_MIN)),
    emailsMax: Math.max(1, Math.round(companies * EMAIL_YIELD_MAX)),
    emailsTypical: Math.max(1, Math.round(companies * EMAIL_YIELD_RATE)),
  }
}

export interface JobSummary {
  companies_saved?: number
  places_found?: number
  websites_scanned?: number
  emails_found?: number
  without_email?: number
  max_results_requested?: number
}

export interface JobProgressView {
  phaseTitle: string
  detail: string
  percent: number
  indeterminate?: boolean
}

function num(config: Record<string, unknown> | undefined, key: string): number | undefined {
  const v = config?.[key]
  return typeof v === 'number' && !Number.isNaN(v) ? v : undefined
}

export function getJobSummary(job: Job): JobSummary | null {
  const raw = job.config?.summary
  if (raw && typeof raw === 'object') {
    return raw as JobSummary
  }
  if (job.job_type !== 'google_places' || job.status !== 'completed') {
    return null
  }
  const emails = num(job.config, 'emails_found')
  const places = num(job.config, 'places_found') ?? num(job.config, 'places_count') ?? job.results_count
  if (places === undefined && emails === undefined) return null
  return {
    companies_saved: job.results_count,
    places_found: places,
    websites_scanned: num(job.config, 'websites_count'),
    emails_found: emails,
    without_email: places !== undefined && emails !== undefined ? Math.max(0, places - emails) : undefined,
    max_results_requested: num(job.config, 'max_results_requested'),
  }
}

function parseUtc(iso?: string | null): Date | null {
  if (!iso) return null
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? null : d
}

export function getJobProgressView(job: Job): JobProgressView | null {
  if (job.status !== 'running' && job.status !== 'pending') {
    return null
  }

  const config = job.config ?? {}

  if (job.status === 'pending') {
    const scheduled = parseUtc(job.scheduled_start_at)
    const now = Date.now()
    if (scheduled && scheduled.getTime() > now) {
      const when = scheduled.toLocaleString('de-DE', {
        day: '2-digit',
        month: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
      })
      return {
        phaseTitle: 'Geplant',
        detail: `Start automatisch ab ${when}`,
        percent: 0,
        indeterminate: true,
      }
    }
    const phase = typeof config.pipeline_phase === 'string' ? config.pipeline_phase : ''
    if (!phase && !job.started_at && job.progress === 0) {
      const created = parseUtc(job.created_at)
      const waitingMin = created
        ? Math.max(0, Math.floor((now - created.getTime()) / 60000))
        : 0
      return {
        phaseTitle: 'Warteschlange',
        detail: waitingMin > 2
          ? `Start wird nachgezogen (${waitingMin} Min.) — Backend muss laufen`
          : 'Start in Kürze — Worker wird verbunden…',
        percent: 5,
        indeterminate: true,
      }
    }
  }

  const phase = typeof config.pipeline_phase === 'string' ? config.pipeline_phase : ''
  const placesFound = num(config, 'places_found') ?? num(config, 'places_count')
  const placesTarget = num(config, 'places_target') ?? num(config, 'max_results_requested')
  const enrichTotal = num(config, 'enrich_total') ?? 0
  const enrichDone = num(config, 'enrich_done') ?? Math.max(0, job.progress - (placesFound ?? 0))
  const emailsFound = num(config, 'emails_found') ?? 0

  if (job.job_type === 'google_places') {
    if (phase === 'google_search' || (!placesFound && job.progress === 0)) {
      const target = placesTarget ? ` (Ziel: bis zu ${placesTarget})` : ''
      return {
        phaseTitle: 'Phase 1/2 · Google',
        detail: typeof config.message === 'string'
          ? config.message
          : `Unternehmen werden gesucht${target}…`,
        percent: 8,
        indeterminate: true,
      }
    }
    if (phase === 'google_save' || (placesFound && phase !== 'enrich' && enrichTotal === 0)) {
      return {
        phaseTitle: 'Phase 1/2 · Google',
        detail: placesFound
          ? `${placesFound} Unternehmen gefunden – werden gespeichert…`
          : 'Treffer werden gespeichert…',
        percent: placesTarget && placesFound
          ? Math.min(35, Math.round((placesFound / placesTarget) * 30) + 5)
          : 20,
      }
    }
    if (phase === 'enrich' || enrichTotal > 0) {
      const enrichPct = enrichTotal > 0
        ? Math.round((enrichDone / enrichTotal) * 70)
        : 0
      return {
        phaseTitle: 'Phase 2/2 · E-Mail',
        detail: enrichTotal > 0
          ? `${enrichDone} / ${enrichTotal} Websites · ${emailsFound} E-Mails bisher`
          : `${emailsFound} E-Mails bisher`,
        percent: Math.min(99, 30 + enrichPct),
      }
    }
  }

  if (job.job_type === 'bulk_enrich') {
    const processed = num(config, 'processed') ?? job.progress
    const total = job.total || processed
    return {
      phaseTitle: 'E-Mail-Anreicherung',
      detail: `${emailsFound} E-Mails · ${processed} / ${total} durchsucht`,
      percent: total > 0 ? Math.round((processed / total) * 100) : 0,
    }
  }

  if (job.job_type === 'lead_import') {
    const total = job.total || num(config, 'row_count') || 0
    const current = job.progress
    const imported = num(config, 'imported') ?? 0
    const dup = num(config, 'duplicates_skipped') ?? 0
    const filename = typeof config.filename === 'string' ? config.filename : 'Import'
    const phase = typeof config.pipeline_phase === 'string' ? config.pipeline_phase : ''
    if (phase === 'preparing' || phase === 'parsing' || (current === 0 && total > 0)) {
      return {
        phaseTitle: 'Lead-Import',
        detail: `Vorbereitung · ${total.toLocaleString('de-DE')} Zeilen (Dedup-Cache & Datei)…`,
        percent: 3,
        indeterminate: true,
      }
    }
    return {
      phaseTitle: 'Lead-Import',
      detail:
        total > 0
          ? `${current.toLocaleString('de-DE')} / ${total.toLocaleString('de-DE')} Zeilen · ${imported.toLocaleString('de-DE')} importiert${dup > 0 ? ` · ${dup} Duplikat(e)` : ''}`
          : `${filename} wird verarbeitet…`,
      percent: total > 0 ? Math.min(99, Math.round((current / total) * 100)) : 5,
      indeterminate: total === 0,
    }
  }

  if (job.total > 0) {
    return {
      phaseTitle: 'Verarbeitung',
      detail: `${job.progress} / ${job.total} Schritte`,
      percent: Math.round((job.progress / job.total) * 100),
    }
  }

  return null
}

export function formatJobCompletionMessage(job: Job): string | null {
  if (job.status !== 'completed') return null

  const summary = getJobSummary(job)
  if (summary && job.job_type === 'google_places') {
    const companies = summary.places_found ?? summary.companies_saved ?? job.results_count
    const emails = summary.emails_found ?? num(job.config, 'emails_found') ?? 0
    const websites = summary.websites_scanned ?? 0
    const requested = summary.max_results_requested
    const requestedHint = requested
      ? ` (Ziel war bis zu ${requested} Unternehmen)`
      : ''
    return (
      `Lauf #${job.id} abgeschlossen${requestedHint}: `
      + `${companies} Unternehmen gespeichert, `
      + `${websites} Websites geprüft, `
      + `${emails} mit E-Mail. `
      + `In der Lead-Liste Filter „Hat E-Mail“ nutzen für Kontakte.`
    )
  }

  if (job.job_type === 'bulk_enrich') {
    const emails = num(job.config, 'emails_found') ?? job.results_count
    const processed = num(job.config, 'processed')
    const suffix = processed !== undefined ? ` (${processed} Websites durchsucht)` : ''
    return `E-Mail-Anreicherung abgeschlossen: ${emails} neue E-Mails${suffix}.`
  }

  if (job.job_type === 'lead_import') {
    const summary = formatLeadImportSummary({
      imported: num(job.config, 'imported') ?? job.results_count ?? 0,
      skipped: num(job.config, 'skipped') ?? 0,
      duplicates_skipped: num(job.config, 'duplicates_skipped') ?? 0,
      invalid_email_skipped: num(job.config, 'invalid_email_skipped') ?? 0,
      group_name:
        typeof job.config?.group_name === 'string' ? job.config.group_name : null,
    })
    return summary.toast
  }

  if (job.results_count > 0) {
    return `Job #${job.id} abgeschlossen: ${job.results_count} Ergebnisse.`
  }

  return null
}
