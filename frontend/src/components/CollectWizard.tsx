import { useEffect, useState } from 'react'
import { ArrowRight, Building2, Check, Database, Download, Layers, Loader2, MapPin, Plus, Search, SlidersHorizontal, X } from 'lucide-react'
import { apiUrl, type Job } from '../lib/api'
import { CITY_SUGGESTIONS, type CollectConfig, DEFAULT_ENRICH_FIELDS, buildEnrichFields, INDUSTRY_SUGGESTIONS, type ScraperCapabilities } from '../lib/scraperFields'
import JobProgress from './JobProgress'
import { getJobDisplayName, getJobStatusLabel } from '../lib/jobs'
import './discoverWorkspace.css'
import { discoverRunStatus } from '../lib/discoverDisplay'
import { discoverResultIds } from '../lib/discoverResults'
import { normalizeDiscoverQueries, validateDiscoverInput, DISCOVER_RUN_RAW_LIMIT } from '../lib/discoverInput'

interface Props {
  loading: boolean
  onLaunch: (config: CollectConfig) => Promise<void>
  onImportCsv: (e: React.ChangeEvent<HTMLInputElement>, sourceType: string) => void
  jobs?: Job[]
  onShowResults?: (job: Job) => void
  onShowJobs?: () => void
}
const targets = [50, 100, 300, 600]
const count = (n: number) => n.toLocaleString('de-DE')


export default function CollectWizard({ loading, onLaunch, onImportCsv, jobs = [], onShowResults, onShowJobs }: Props) {
  const [queries, setQueries] = useState<string[]>([])
  const [draft, setDraft] = useState('')
  const [location, setLocation] = useState('')
  const [target, setTarget] = useState(100)
  const [radius, setRadius] = useState(50)
  const [groupName, setGroupName] = useState('')
  const [fields, setFields] = useState(DEFAULT_ENRICH_FIELDS)
  const [advanced, setAdvanced] = useState(false)
  const [capabilities, setCapabilities] = useState<ScraperCapabilities | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    fetch(apiUrl('/api/meta/scraper-fields')).then(r => { if (!r.ok) throw new Error(); return r.json() })
      .then(data => { if (active) setCapabilities(data) }).catch(() => {})
    return () => { active = false }
  }, [])

  function addIndustry(value: string) {
    try {
      const selected = normalizeDiscoverQueries([...queries, value])
      if (!value.trim()) throw new Error('Bitte eine Branche eingeben.')
      setQueries(selected); setDraft(''); setError('')
    } catch (error) { setError(error instanceof Error ? error.message : 'Bitte Branchen prüfen.') }
  }
  async function launch(e: React.FormEvent) {
    e.preventDefault()
    try {
      const valid = validateDiscoverInput(queries, draft, location, target)
      setQueries(valid.queries); setDraft(''); setError('')
      await onLaunch({ query: valid.queries[0], queries: valid.queries, location: valid.location, max_results: valid.target,
        deep_search: true, radius_km: radius, with_email: true, enrich_impressum: true,
        enrich_fields: buildEnrichFields(fields), use_playwright: false, tags: [],
        group_name: groupName.trim() || `${valid.queries.slice(0, 2).join(' + ')} · ${valid.location}` })
    } catch (error) { setError(error instanceof Error ? error.message : 'Bitte Suchauswahl prüfen.') }
  }
  const recent = jobs.filter(job => job.job_type === 'google_places').slice(0, 5)
  return <div className="discover-workspace">
    <header className="discover-heading"><div><p className="keynote-kicker"><Search size={16} /> DISCOVER · UNTERNEHMEN FINDEN</p><h2>Deine Zielgruppe.<br /><span className="text-brand-400">In einer klaren Suche.</span></h2><p>Mehrere Branchen kombinieren, Suchlauf verfolgen und deine Ergebnisse als Datenbank exportieren.</p></div><a href="/datenbanken" className="btn-secondary"><Database size={16} /> Fertige Datenbank kaufen <ArrowRight size={15} /></a></header>
    <div className="discover-steps" aria-label="Ablauf"><span>01 · Zielgruppe wählen</span><span>02 · Suche verfolgen</span><span>03 · Ergebnisse & Download</span></div>
    <div className="discover-layout">
      <form onSubmit={e => void launch(e)} className="discover-panel discover-filters">
        <div className="discover-panel-heading"><Building2 size={18} /><h3>Zielgruppe zusammenstellen</h3></div>
        <label htmlFor="discover-industry">Branchen <span>{queries.length}/10 ausgewählt</span></label>
        <div className="discover-input-action"><input id="discover-industry" className="input" maxLength={120} value={draft} onChange={e => setDraft(e.target.value)} placeholder="z. B. Spedition oder Software" onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); addIndustry(draft) } }} /><button className="btn-secondary" type="button" onClick={() => addIndustry(draft)} aria-label="Branche hinzufügen"><Plus size={17} /></button></div>
        {queries.length > 0 && <div className="discover-chips" aria-label="Ausgewählte Branchen">{queries.map(q => <button key={q} type="button" onClick={() => setQueries(queries.filter(value => value !== q))} aria-label={`${q} entfernen`}>{q}<X size={13} /></button>)}</div>}
        <p className="discover-help">Treffer aus allen ausgewählten Branchen werden zusammengeführt. Doppelte Unternehmen werden abgeglichen.</p>
        <div className="discover-suggestions">{INDUSTRY_SUGGESTIONS.slice(0, 8).map(ind => <button key={ind} type="button" disabled={queries.includes(ind) || queries.length >= 10} onClick={() => addIndustry(ind)}>{queries.includes(ind) ? <Check size={12} /> : <Plus size={12} />}{ind}</button>)}</div>
        <label htmlFor="discover-location"><MapPin size={14} /> Stadt oder Region</label><input id="discover-location" className="input" list="discover-cities" required minLength={2} maxLength={120} value={location} onChange={e => setLocation(e.target.value)} placeholder="z. B. Frankfurt am Main" /><datalist id="discover-cities">{CITY_SUGGESTIONS.map(city => <option key={city} value={city} />)}</datalist>
        <label htmlFor="discover-target">Suchmenge für diesen Lauf <span>Bis zu dieser Anzahl Unternehmen</span></label>
        <div className="discover-targets">{targets.map(n => <button key={n} type="button" aria-pressed={target === n} className={target === n ? 'active' : ''} onClick={() => setTarget(n)}>{count(n)}</button>)}</div>
        <input id="discover-target" className="input" type="number" min={1} max={600} step={1} required value={Number.isNaN(target) ? '' : target} onChange={e => setTarget(e.target.valueAsNumber)} />
        <div className="discover-budget"><Layers size={17} /><div><strong>Dieser Suchlauf: höchstens {count(Math.min(Number.isFinite(target) && target > 0 ? target : 1, DISCOVER_RUN_RAW_LIMIT))} Roh-Treffer.</strong><p>Die Suchmenge ist eine Obergrenze, keine Lieferzusage. Ein Lauf nutzt höchstens 30 Google-Suchseiten mit bis zu 600 Roh-Treffern. Dubletten und fehlende Kontaktdaten können die nutzbare Menge weiter verringern.</p><p>Große Bestände: Bis zu 60.000 vorhandene Leads lassen sich exportieren. Automatischer Bulkimport ist noch nicht verfügbar. Nach diesem Lauf wird nicht automatisch weitergesucht.</p><p>Ein neuer Lauf verbraucht einen Discover-Credit. Wiederholte gleiche Suchen können dieselben Unternehmen liefern.</p></div></div>
        <label htmlFor="discover-group">Ergebnisordner</label><input id="discover-group" className="input" maxLength={120} value={groupName} onChange={e => setGroupName(e.target.value)} placeholder="Automatisch: Branchen · Region" />
        <button className="discover-advanced-toggle" type="button" aria-expanded={advanced} onClick={() => setAdvanced(!advanced)}><SlidersHorizontal size={15} /> Suchradius & Datenfelder</button>
        {advanced && <div className="discover-advanced"><label htmlFor="discover-radius">Suchradius <span>{radius} km</span></label><input id="discover-radius" type="range" min={1} max={100} step={1} value={radius} onChange={e => setRadius(Number(e.target.value))} className="w-full" /><p className="discover-help">Zusätzliche Kontaktdaten werden auf gefundenen Unternehmenswebsites gesucht. E-Mail-Adressen sind nicht garantiert.</p><div className="discover-field-list">{(capabilities?.impressum_fields ?? []).map(field => <label key={field.key}><input type="checkbox" checked={fields.includes(field.key)} disabled={field.key === 'email'} onChange={() => setFields(old => old.includes(field.key) ? old.filter(f => f !== field.key) : [...old, field.key])} />{field.label}</label>)}</div>{!capabilities && <p className="discover-help">Standardfelder: E-Mail, Telefon, Unternehmensdaten und Geschäftsführung, soweit verfügbar.</p>}</div>}
        {error && <p role="alert" className="text-sm text-red-300">{error}</p>}
        <button type="submit" disabled={loading} className="btn-primary discover-launch">{loading ? <Loader2 size={17} className="animate-spin" /> : <Search size={17} />}{loading ? 'Suchlauf wird vorbereitet…' : 'Begrenzten Suchlauf starten'}<ArrowRight size={17} /></button>
      </form>
      <div className="discover-results"><section className="discover-panel"><div className="discover-panel-heading"><Search size={18} /><h3>Deine Suchläufe</h3>{onShowJobs && <button className="discover-link" onClick={onShowJobs} type="button">Alle anzeigen</button>}</div>
        <p className="discover-help">Hier erscheint der tatsächliche Fortschritt. Ergebnisse bleiben in deinem Workspace gespeichert.</p>
        {recent.length ? <div className="discover-runs">{recent.map(job => {
          const detail = (job.config?.discover ?? {}) as Record<string, unknown>
          const reason = discoverRunStatus(job.status, detail)
          return <article key={job.id} className="discover-run"><div className="discover-run-title"><strong>{getJobDisplayName(job)}</strong><span>{getJobStatusLabel(job)}</span></div><div className="discover-run-meta"><span>#{job.id} · {new Date(job.created_at).toLocaleString('de-DE')}</span><span>{count(discoverResultIds(job.config)?.length ?? job.results_count)} Treffer · {count(job.results_count)} neu gespeichert</span></div><JobProgress job={job} />{typeof detail.provider_requests_used === 'number' && <p className="discover-help">Suchseiten: {detail.provider_requests_used} / {Number(detail.provider_request_limit) || 30} · {reason}</p>}{job.error_message && <p className="text-sm text-amber-300 mt-3">{job.error_message}</p>}<button className="btn-secondary mt-4" type="button" onClick={() => onShowResults?.(job)} disabled={!onShowResults}><Download size={15} /> Ergebnisse öffnen & exportieren<ArrowRight size={15} /></button></article>
        })}</div> : <div className="discover-empty"><Database size={38} /><h3>Deine nächste Datenbank beginnt hier</h3><p>Wähle links deine Branchen und die Region. Nach dem Start siehst du hier Fortschritt und Ergebnisse.</p></div>}
      </section><section className="discover-panel discover-export-note"><Download size={22} /><div><h3>Vom Suchlauf zur nutzbaren Liste</h3><p>Öffne die Ergebnisse, prüfe die Unternehmen und wähle die gewünschten Zeilen. Im Export entscheidest du zwischen CSV und Excel.</p><p>Eine gefundene E-Mail-Adresse ist keine Einwilligung für Werbe-E-Mails.</p><label className="discover-link">Eigene Daten importieren<input type="file" accept=".csv" className="hidden" onChange={e => onImportCsv(e, 'csv_import')} /></label></div></section></div>
    </div>
  </div>
}
