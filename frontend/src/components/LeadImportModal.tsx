import { useCallback, useMemo, useRef, useState } from 'react'
import {
  Upload, X, FileSpreadsheet, ChevronRight, ChevronLeft,
  AlertCircle, Loader2, CheckCircle2,
} from 'lucide-react'
import { api, isTransientConnectionError, LeadGroupSummary } from '../lib/api'
import { ApiError } from '../lib/toast'
import FancySelect from './FancySelect'
import type { JobProgressView } from '../lib/jobProgress'
import { extractMappedImportRows, parseLeadImportFile } from '../lib/leadImportParse'
import {
  LEAD_IMPORT_FIELDS,
  LEAD_IMPORT_STATUS_OPTIONS,
  type LeadImportDestination,
  type LeadImportPreview,
  formatLeadImportSummary,
  type LeadImportReviewContext,
  type LeadImportResult,
  type LeadImportSummaryView,
  type LeadImportTargetField,
} from '../lib/leadImport'

type Props = {
  open: boolean
  onClose: () => void
  groups: LeadGroupSummary[]
  title?: string
  subtitle?: string
  /** Nach Import: KI-Review vor Ordner-Zuordnung (Gruppe wird zurückgestellt). */
  postImportReview?: boolean
  onReview?: (context: LeadImportReviewContext) => void
  onSuccess?: (result: { imported: number; groupName?: string }) => void
  onMessage?: (msg: string) => void
  /** Job in Pulse/Jobs-Liste sichtbar machen */
  onJobStarted?: (jobId: number) => void
}

type Step = 'upload' | 'configure' | 'importing' | 'done'

const ACCEPT = '.csv,.xlsx,.xls,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'

export default function LeadImportModal({
  open,
  onClose,
  groups,
  title = 'Leads importieren',
  subtitle = 'CSV oder Excel — Spalten werden automatisch erkannt, du kannst alles nachjustieren.',
  postImportReview = false,
  onReview,
  onSuccess,
  onMessage,
}: Props) {
  const [step, setStep] = useState<Step>('upload')
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<LeadImportPreview | null>(null)
  const [mapping, setMapping] = useState<Record<string, string>>({})
  const [status, setStatus] = useState('new')
  const [industry, setIndustry] = useState('')
  const [destination, setDestination] = useState<LeadImportDestination>('all')
  const [groupId, setGroupId] = useState('')
  const [newGroupName, setNewGroupName] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [importProgress, setImportProgress] = useState<JobProgressView | null>(null)
  const [importResult, setImportResult] = useState<LeadImportResult | null>(null)
  const [importSummary, setImportSummary] = useState<LeadImportSummaryView | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  const columnOptions = useMemo(
    () => [
      { value: '', label: '— Nicht zuordnen —' },
      ...(preview?.columns ?? []).map(c => ({ value: c, label: c })),
    ],
    [preview?.columns],
  )

  const reset = useCallback(() => {
    setStep('upload')
    setFile(null)
    setPreview(null)
    setMapping({})
    setStatus('new')
    setIndustry('')
    setDestination('all')
    setGroupId('')
    setNewGroupName('')
    setError(null)
    setBusy(false)
    setImportProgress(null)
    setImportResult(null)
    setImportSummary(null)
  }, [])

  const groupLabelForSummary = useMemo(() => {
    if (destination === 'existing_group') {
      return groups.find(g => String(g.id) === groupId)?.name ?? null
    }
    if (destination === 'new_group') return newGroupName.trim() || null
    return null
  }, [destination, groupId, groups, newGroupName])

  const dismissAfterImport = useCallback(() => {
    if (importResult && importSummary) {
      const leadIds = importResult.imported_lead_ids ?? []
      if (importSummary.opensReview && leadIds.length > 0) {
        const groupMeta =
          destination === 'existing_group'
            ? {
                groupId: Number(groupId),
                groupName: groups.find(g => String(g.id) === groupId)?.name,
              }
            : destination === 'new_group'
              ? { groupName: newGroupName.trim() }
              : {}
        onReview?.({
          leadIds,
          imported: importResult.imported,
          skipped: importResult.skipped,
          duplicates_skipped: importResult.duplicates_skipped,
          invalid_email_skipped: importResult.invalid_email_skipped,
          destination,
          ...groupMeta,
        })
      } else {
        onSuccess?.({
          imported: importResult.imported,
          groupName: importResult.group_name ?? groupLabelForSummary ?? undefined,
        })
      }
    }
    reset()
    onClose()
  }, [
    destination,
    groupId,
    groupLabelForSummary,
    groups,
    importResult,
    importSummary,
    newGroupName,
    onClose,
    onReview,
    onSuccess,
    reset,
  ])

  const handleClose = () => {
    if (busy && step === 'importing') return
    if (step === 'done') {
      dismissAfterImport()
      return
    }
    reset()
    onClose()
  }

  const applyPreview = (data: LeadImportPreview, f: File) => {
    setPreview(data)
    setFile(f)
    const m: Record<string, string> = {}
    for (const field of LEAD_IMPORT_FIELDS) {
      const col = data.suggested_mapping[field.key]
      if (col) m[field.key] = col
    }
    setMapping(m)
    setStep('configure')
    setError(null)
  }

  const runPreview = async (f: File) => {
    setBusy(true)
    setError(null)
    try {
      const data = await parseLeadImportFile(f)
      applyPreview(data, f)
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Vorschau fehlgeschlagen')
    } finally {
      setBusy(false)
    }
  }

  const onPickFile = (f: File | undefined) => {
    if (!f) return
    const lower = f.name.toLowerCase()
    if (!lower.endsWith('.csv') && !lower.endsWith('.xlsx') && !lower.endsWith('.xls')) {
      setError('Bitte CSV oder Excel (.xlsx) hochladen.')
      return
    }
    void runPreview(f)
  }

  const setMap = (key: LeadImportTargetField, col: string) => {
    setMapping(prev => {
      const next = { ...prev }
      if (!col) delete next[key]
      else next[key] = col
      return next
    })
  }

  const canImport = useMemo(() => {
    if (!mapping.company_name?.trim()) return false
    if (!industry.trim()) return false
    if (destination === 'existing_group' && !groupId) return false
    if (destination === 'new_group' && !newGroupName.trim()) return false
    return true
  }, [mapping, industry, destination, groupId, newGroupName])

  const finishImport = (result: LeadImportResult) => {
    const summary = formatLeadImportSummary(result, {
      postImportReview,
      groupLabel: result.group_name ?? groupLabelForSummary,
    })
    setImportResult(result)
    setImportSummary(summary)
    setStep('done')
    setBusy(false)
    onMessage?.(summary.toast)
  }

  const IMPORT_CHUNK_SIZE = 200

  const runImport = async () => {
    if (!file || !preview || !canImport) return
    setStep('importing')
    setBusy(true)
    setError(null)
    setImportProgress({
      phaseTitle: 'Lead-Import',
      detail: `${preview.row_count.toLocaleString('de-DE')} Zeilen — Import wird vorbereitet…`,
      percent: 2,
      indeterminate: true,
    })
    try {
      const column_mapping: Record<string, string | null> = {}
      for (const field of LEAD_IMPORT_FIELDS) {
        column_mapping[field.key] = mapping[field.key] || null
      }
      const matrix = preview.parsed_matrix
      if (!matrix?.length) {
        throw new Error('Import-Daten fehlen — bitte Datei erneut wählen.')
      }

      await api.assertImportChunkAvailable()

      const deferGroup = postImportReview && destination !== 'all'
      const mappedRows = extractMappedImportRows(matrix, mapping as Record<string, string>)
      const totalChunks = Math.max(1, Math.ceil(mappedRows.length / IMPORT_CHUNK_SIZE))
      let sessionId: string | undefined

      for (let chunkIndex = 0; chunkIndex < totalChunks; chunkIndex++) {
        const chunkRows = mappedRows.slice(
          chunkIndex * IMPORT_CHUNK_SIZE,
          (chunkIndex + 1) * IMPORT_CHUNK_SIZE,
        )
        setImportProgress({
          phaseTitle: 'Lead-Import',
          detail: `Block ${chunkIndex + 1} von ${totalChunks} — ${preview.row_count.toLocaleString('de-DE')} Zeilen gesamt…`,
          percent: Math.min(95, 5 + Math.round(((chunkIndex + 0.5) / totalChunks) * 90)),
        })

        let lastErr: unknown
        for (let attempt = 0; attempt < 4; attempt++) {
          try {
            const res = await api.importLeadChunk({
              session_id: sessionId,
              chunk_index: chunkIndex,
              total_chunks: totalChunks,
              rows: chunkRows,
              meta:
                chunkIndex === 0
                  ? {
                      filename: preview.filename,
                      status,
                      industry: industry.trim(),
                      destination,
                      group_id: destination === 'existing_group' ? Number(groupId) : undefined,
                      group_name: destination === 'new_group' ? newGroupName.trim() : undefined,
                      defer_group_assignment: deferGroup,
                      row_count: preview.row_count,
                    }
                  : undefined,
            })
            sessionId = res.session_id
            if (res.done) {
              setBusy(false)
              finishImport({
                imported: res.imported,
                skipped: res.skipped,
                duplicates_skipped: res.duplicates_skipped,
                invalid_email_skipped: res.invalid_email_skipped,
                group_id: res.group_id ?? null,
                group_name: res.group_name ?? null,
                imported_lead_ids: res.imported_lead_ids,
                group_deferred: res.group_deferred,
              })
              return
            }
            lastErr = undefined
            break
          } catch (e) {
            lastErr = e
            if (!isTransientConnectionError(e) || attempt >= 3) throw e
            setImportProgress(prev => ({
              phaseTitle: 'Lead-Import',
              detail: `Block ${chunkIndex + 1}/${totalChunks} — Verbindung unterbrochen, erneuter Versuch (${attempt + 2}/4)…`,
              percent: prev?.percent ?? 10,
              indeterminate: true,
            }))
            await new Promise(r => window.setTimeout(r, (attempt + 2) * 1500))
          }
        }
        if (lastErr) throw lastErr
      }
    } catch (e: unknown) {
      const detail = e instanceof Error ? e.message : 'Import konnte nicht gestartet werden'
      const reqId = e instanceof ApiError ? e.requestId : undefined
      setError(reqId ? `${detail} (Support-ID: ${reqId})` : detail)
      setStep('configure')
      setBusy(false)
    }
  }

  if (!open) return null

  return (
    <div
      className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm"
      role="dialog"
      aria-labelledby="import-modal-title"
    >
      <div className="fancy-modal w-full max-w-2xl relative max-h-[90vh] overflow-y-auto">
        <button
          type="button"
          onClick={handleClose}
          disabled={busy && step === 'importing'}
          aria-label="Schließen"
          className="absolute top-4 right-4 w-8 h-8 rounded-full border border-white/10 bg-black/30
            flex items-center justify-center text-slate-400 hover:text-white hover:bg-white/10 transition-all z-10"
        >
          <X className="w-4 h-4" strokeWidth={2} />
        </button>

        <div className="keynote-kicker mb-2 pr-10">
          <Upload className="w-4 h-4" />
          Import
        </div>
        <h3 id="import-modal-title" className="text-xl font-bold text-white pr-10">
          {title}
        </h3>
        <p className="text-sm text-slate-400 mt-2 mb-5">
          {subtitle}
        </p>

        {error && (
          <div className="mb-4 flex gap-2 items-start text-sm text-red-300/90 bg-red-500/10 border border-red-500/20 rounded-xl px-3 py-2">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {step === 'upload' && (
          <>
            <div
              className={`lead-import-drop ${busy ? 'opacity-60 pointer-events-none' : ''}`}
              onDragOver={e => { e.preventDefault(); e.stopPropagation() }}
              onDrop={e => {
                e.preventDefault()
                const f = e.dataTransfer.files[0]
                onPickFile(f)
              }}
              onClick={() => inputRef.current?.click()}
              role="button"
              tabIndex={0}
              onKeyDown={e => {
                if (e.key === 'Enter' || e.key === ' ') inputRef.current?.click()
              }}
            >
              <input
                ref={inputRef}
                type="file"
                accept={ACCEPT}
                className="hidden"
                onChange={e => onPickFile(e.target.files?.[0])}
              />
              {busy ? (
                <Loader2 className="w-10 h-10 text-brand-400 animate-spin mx-auto mb-3" />
              ) : (
                <FileSpreadsheet className="w-10 h-10 text-brand-400 mx-auto mb-3" />
              )}
              <p className="text-sm text-slate-200 font-medium text-center">
                Datei hier ablegen oder klicken
              </p>
              <p className="text-xs text-slate-500 text-center mt-1">CSV, XLSX · bis 50.000 Zeilen · max. 50 MB</p>
            </div>
          </>
        )}

        {step === 'configure' && preview && (
          <>
            <p className="text-xs text-slate-500 mb-4">
              <span className="text-brand-200 font-medium">{preview.filename}</span>
              {' · '}
              {preview.row_count.toLocaleString('de-DE')} Zeilen erkannt
            </p>

            <p className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold mb-2">
              Spalten zuordnen
            </p>
            <div className="space-y-2.5 mb-5">
              {LEAD_IMPORT_FIELDS.map(field => (
                <div
                  key={field.key}
                  className="grid grid-cols-1 sm:grid-cols-[minmax(0,9rem)_1fr] gap-1.5 sm:gap-3 items-center"
                >
                  <span className="text-xs text-slate-400">
                    {field.label}
                    {field.required && <span className="text-brand-400"> *</span>}
                  </span>
                  <FancySelect
                    value={mapping[field.key] ?? ''}
                    onChange={v => setMap(field.key, v)}
                    options={columnOptions}
                    placeholder="Spalte wählen…"
                  />
                </div>
              ))}
            </div>

            {preview.sample_rows.length > 0 && (
              <div className="mb-5 overflow-x-auto rounded-xl border border-white/10">
                <table className="w-full text-[11px] text-left">
                  <thead>
                    <tr className="bg-white/5 text-slate-500">
                      {preview.columns.map(c => (
                        <th key={c} className="px-2 py-1.5 font-medium whitespace-nowrap">{c}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {preview.sample_rows.map((row, i) => (
                      <tr key={i} className="border-t border-white/5 text-slate-400">
                        {preview.columns.map(c => (
                          <td key={c} className="px-2 py-1.5 whitespace-nowrap max-w-[8rem] truncate">
                            {row[c] ?? '—'}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
                <p className="text-[10px] text-slate-600 px-2 py-1">Vorschau (erste Zeilen)</p>
              </div>
            )}

            <p className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold mb-2">
              Einstellungen
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-5">
              <div>
                <label className="text-xs text-slate-400 mb-1.5 block">Quelle</label>
                <div className="input opacity-80 cursor-not-allowed text-slate-300">Import</div>
              </div>
              <div>
                <label className="text-xs text-slate-400 mb-1.5 block">Status</label>
                <FancySelect
                  value={status}
                  onChange={setStatus}
                  options={LEAD_IMPORT_STATUS_OPTIONS.map(o => ({ value: o.value, label: o.label }))}
                />
              </div>
              <div className="sm:col-span-2">
                <label className="text-xs text-slate-400 mb-1.5 block">
                  Branche <span className="text-brand-400">*</span>
                </label>
                <input
                  className="input w-full"
                  value={industry}
                  onChange={e => setIndustry(e.target.value)}
                  placeholder="z. B. Maschinenbau — gilt für alle importierten Zeilen"
                />
              </div>
            </div>

            <p className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold mb-2">
              Ziel
            </p>
            <div className="space-y-2 mb-5">
              {(
                [
                  { id: 'all' as const, label: 'Alle Datensätze', hint: 'Nur in die Lead-Datenbank' },
                  { id: 'existing_group' as const, label: 'Bestehende Gruppe', hint: 'Ordner auswählen' },
                  { id: 'new_group' as const, label: 'Neue Gruppe anlegen', hint: 'Name vergeben' },
                ] as const
              ).map(opt => (
                <label
                  key={opt.id}
                  className={`flex items-start gap-3 p-3 rounded-xl border cursor-pointer transition-colors ${
                    destination === opt.id
                      ? 'border-brand-500/40 bg-brand-500/10'
                      : 'border-white/10 hover:border-white/20'
                  }`}
                >
                  <input
                    type="radio"
                    name="import-dest"
                    className="mt-1"
                    checked={destination === opt.id}
                    onChange={() => setDestination(opt.id)}
                  />
                  <span>
                    <span className="text-sm text-slate-200 font-medium block">{opt.label}</span>
                    <span className="text-xs text-slate-500">{opt.hint}</span>
                  </span>
                </label>
              ))}
              {destination === 'existing_group' && (
                <FancySelect
                  value={groupId}
                  onChange={setGroupId}
                  options={[
                    { value: '', label: 'Gruppe wählen…' },
                    ...groups.map(g => ({
                      value: String(g.id),
                      label: g.name,
                      hint: `${g.stats.total} Leads`,
                    })),
                  ]}
                  placeholder="Gruppe wählen…"
                  className="ml-8"
                />
              )}
              {destination === 'new_group' && (
                <input
                  className="input w-full ml-8"
                  value={newGroupName}
                  onChange={e => setNewGroupName(e.target.value)}
                  placeholder="Name der neuen Gruppe"
                />
              )}
            </div>

            <div className="flex flex-wrap gap-2 justify-end">
              <button
                type="button"
                className="btn-secondary flex items-center gap-1"
                disabled={busy}
                onClick={() => {
                  setStep('upload')
                  setPreview(null)
                  setFile(null)
                }}
              >
                <ChevronLeft className="w-4 h-4" />
                Andere Datei
              </button>
              <button
                type="button"
                className="btn-primary flex items-center gap-1"
                disabled={!canImport || busy}
                onClick={() => void runImport()}
              >
                {preview.row_count.toLocaleString('de-DE')} importieren
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          </>
        )}

        {step === 'importing' && (
          <div className="py-8 flex flex-col items-center gap-4 text-slate-400 w-full px-2">
            <Loader2 className="w-10 h-10 text-brand-400 animate-spin" />
            <div className="w-full max-w-md text-center">
              <p className="text-sm text-slate-200 font-medium">
                {importProgress?.phaseTitle ?? 'Lead-Import'}
              </p>
              <p className="text-xs text-slate-500 mt-1">
                {importProgress?.detail ?? 'Import läuft…'}
              </p>
            </div>
            <div className="w-full max-w-md h-2 rounded-full bg-white/10 overflow-hidden">
              <div
                className={`h-full bg-brand-500 transition-all duration-500 ${
                  importProgress?.indeterminate ? 'w-1/3 animate-pulse' : ''
                }`}
                style={
                  importProgress?.indeterminate
                    ? undefined
                    : { width: `${importProgress?.percent ?? 5}%` }
                }
              />
            </div>
            <p className="text-[11px] text-slate-600 text-center max-w-sm">
              Große Listen werden serverseitig verarbeitet — Browser und Verbindung können offen bleiben.
            </p>
          </div>
        )}

        {step === 'done' && importSummary && (
          <div className="py-4 flex flex-col gap-4">
            <div className="flex gap-3 items-start rounded-xl border border-emerald-500/25 bg-emerald-500/10 px-4 py-3">
              <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
              <div>
                <p className="text-sm font-semibold text-emerald-100">{importSummary.title}</p>
                <ul className="mt-2 space-y-1.5 text-xs text-slate-300">
                  {importSummary.lines.map(line => (
                    <li key={line} className="flex gap-2">
                      <span className="text-emerald-400/80 shrink-0">·</span>
                      <span>{line}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
            {importSummary.opensReview && (
              <p className="text-xs text-slate-500 px-1">
                Als Nächstes prüft der KI-Assistent die neu importierten Leads auf Qualität und
                Duplikate innerhalb dieses Uploads.
              </p>
            )}
            <div className="flex justify-end">
              <button type="button" className="btn-primary" onClick={dismissAfterImport}>
                {importSummary.opensReview ? 'Weiter zur Datenprüfung' : 'Fertig'}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
