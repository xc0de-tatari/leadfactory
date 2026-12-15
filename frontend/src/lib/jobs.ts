import { Job } from './api'
import { getJobSummary } from './jobProgress'
import { discoverJobName } from './discoverDisplay'

export function getJobDisplayName(job: Job): string {
  const config = job.config ?? {}
  if (job.job_type === 'google_places') return discoverJobName(config)
  const tags = Array.isArray(config.tags)
    ? config.tags.filter((t): t is string => typeof t === 'string' && t.trim().length > 0 && !t.startsWith('lf-discover-'))
    : []

  if (tags.length > 0) return tags[0]

  const query = typeof config.query === 'string' ? config.query.trim() : ''
  const location = typeof config.location === 'string' ? config.location.trim() : ''

  if (query) {
    if (location && location !== 'Deutschland') {
      return `${query} · ${location}`
    }
    return query
  }

  if (job.job_type === 'csv_import') {
    return config.source_type === 'linkedin_export' ? 'LinkedIn Import' : 'CSV Import'
  }

  if (job.job_type === 'lead_import') {
    const name = typeof config.filename === 'string' ? config.filename : ''
    return name ? `Import · ${name}` : 'Lead-Import'
  }

  if (job.job_type === 'bulk_enrich') {
    return 'E-Mail Anreicherung'
  }

  if (job.job_type === 'impressum_scan') {
    const domains = Array.isArray(config.domains)
      ? config.domains.filter((d): d is string => typeof d === 'string' && d.trim().length > 0)
      : []
    if (domains.length === 1) return domains[0].replace(/^https?:\/\//, '').replace(/\/$/, '')
    if (domains.length > 1) return `Impressum · ${domains.length} Domains`
    return 'Impressum Scan'
  }

  return 'Datensammlung'
}

export function getJobDisplaySubline(job: Job): string | null {
  const config = job.config ?? {}
  const tags = Array.isArray(config.tags) ? config.tags : []
  const query = typeof config.query === 'string' ? config.query.trim() : ''
  const location = typeof config.location === 'string' ? config.location.trim() : ''

  if (job.job_type === 'google_places' && config.with_email !== false) {
    const emails = config.emails_found as number | undefined
    const enrichDone = config.enrich_done as number | undefined
    const enrichTotal = config.enrich_total as number | undefined
    if (job.status === 'running' && typeof enrichDone === 'number' && typeof enrichTotal === 'number' && enrichTotal > 0) {
      return `Phase 2 · ${emails ?? 0} E-Mails (${enrichDone}/${enrichTotal} Websites)`
    }
    if (typeof emails === 'number' && job.status === 'running') {
      return `Google + Impressum · ${emails} E-Mails bisher`
    }
    return 'Google + Impressum · ein Lauf'
  }

  if (tags.length > 0 && query) {
    return location && location !== 'Deutschland' ? `${query} · ${location}` : query
  }

  return null
}

export function isJobInterrupted(job: Job): boolean {
  return job.status === 'failed' && Boolean(job.config?.interrupted)
}

export function canRestartJob(job: Job): boolean {
  return job.status !== 'running'
}

export function getRestartJobLabelForPending(job: Job): string {
  if (job.status === 'pending') return 'Abbrechen & neu starten'
  return getRestartJobLabel(job)
}

export function getJobStatusLabel(job: Job): string {
  if (isJobInterrupted(job)) return 'unterbrochen'
  if (job.status === 'failed') return 'fehlgeschlagen'
  if (job.status === 'pending') {
    const scheduled = job.scheduled_start_at ? new Date(job.scheduled_start_at) : null
    if (scheduled && scheduled.getTime() > Date.now()) return 'geplant'
    return 'ausstehend'
  }
  return job.status
}

export function getRestartJobLabel(job: Job): string {
  const canResume =
    (job.status === 'failed' || job.status === 'cancelled')
    && job.total > 0
    && job.progress < job.total

  if (job.job_type === 'bulk_enrich' && canResume) {
    return 'Fortsetzen'
  }
  if (job.job_type === 'google_places' && canResume) {
    return 'Fortsetzen'
  }
  return 'Neu starten'
}

export function getRestartJobTitle(job: Job): string {
  if (getRestartJobLabel(job) === 'Fortsetzen') {
    return 'Anreicherung fortsetzen (nur noch offene Leads)'
  }
  if (job.job_type === 'bulk_enrich') {
    return 'E-Mail-Anreicherung erneut starten'
  }
  if (job.job_type === 'google_places') {
    if (getRestartJobLabel(job) === 'Fortsetzen') {
      return 'E-Mail-Anreicherung fortsetzen (Google-Suche wird nicht wiederholt)'
    }
    return 'Datensammlung mit gleichen Einstellungen erneut starten'
  }
  if (job.job_type === 'csv_import') {
    return 'CSV-Import erneut ausführen'
  }
  if (job.job_type === 'lead_import') {
    return 'Lead-Import erneut ausführen'
  }
  return 'Job erneut starten'
}

export function getJobResultsLabel(job: Job): string {
  const config = job.config ?? {}
  const summary = getJobSummary(job)

  if (job.job_type === 'lead_import') {
    const imported = (config.imported as number | undefined) ?? job.results_count
    const dup = config.duplicates_skipped as number | undefined
    return dup ? `${imported} importiert · ${dup} Duplikat(e)` : `${imported} importiert`
  }

  if (job.job_type === 'bulk_enrich') {
    const emails = (config.emails_found as number | undefined) ?? job.results_count
    const processed = config.processed as number | undefined
    const suffix = typeof processed === 'number' ? ` · ${processed} Websites` : ''
    return `${emails} E-Mails${suffix}`
  }
  if (job.job_type === 'google_places' && config.with_email !== false) {
    if (summary && job.status === 'completed') {
      const companies = summary.places_found ?? job.results_count
      const emails = summary.emails_found ?? 0
      return `${emails} E-Mails · ${companies} Unternehmen`
    }
    const companies = (config.places_found as number | undefined) ?? job.results_count
    const emails = config.emails_found as number | undefined
    if (typeof emails === 'number') {
      return `${emails} E-Mails · ${companies} Unternehmen`
    }
    return `${companies} Unternehmen`
  }
  return String(job.results_count)
}
