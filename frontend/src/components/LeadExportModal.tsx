import { useMemo, useState } from 'react'
import { Download, FileSpreadsheet, X } from 'lucide-react'
import { api } from '../lib/api'

export type ExportFormat = 'csv' | 'xlsx'

type Props = {
  open: boolean
  onClose: () => void
  selectedLeadIds: number[]
  totalInScope: number
  scopeLabel: string
  isGroupScope: boolean
  selectionCapped?: boolean
  /** Auswahl auf der aktuellen Seite mit E-Mail (Hinweis) */
  selectedWithEmailOnPage: number
  onMessage?: (msg: string) => void
}

export default function LeadExportModal({
  open,
  onClose,
  selectedLeadIds,
  totalInScope,
  scopeLabel,
  isGroupScope,
  selectionCapped,
  selectedWithEmailOnPage,
  onMessage,
}: Props) {
  const [format, setFormat] = useState<ExportFormat>('csv')
  const [busy, setBusy] = useState(false)

  const count = selectedLeadIds.length

  const emailHint = useMemo(() => {
    if (selectedWithEmailOnPage <= 0) return null
    if (selectedWithEmailOnPage >= count) {
      return `Alle ${count} mit E-Mail-Adresse.`
    }
    return `${selectedWithEmailOnPage} mit E-Mail auf dieser Seite (Export enthält alle ${count} ausgewählten Zeilen).`
  }, [count, selectedWithEmailOnPage])

  if (!open) return null

  const run = async () => {
    if (count === 0) {
      onMessage?.('Bitte zuerst Leads in der Tabelle auswählen.')
      return
    }
    if (count > 60_000) {
      onMessage?.('Maximal 60.000 Leads pro Export. Bitte Auswahl verkleinern.')
      return
    }
    setBusy(true)
    try {
      const filters = { lead_ids: selectedLeadIds, page: 1, page_size: 500 }
      if (format === 'xlsx') {
        await api.exportXlsx(filters)
        onMessage?.(`Excel mit ${count} ausgewählten Lead(s) heruntergeladen.`)
      } else {
        await api.exportCsv(filters)
        onMessage?.(`CSV mit ${count} ausgewählten Lead(s) heruntergeladen.`)
      }
      onClose()
    } catch (e: unknown) {
      onMessage?.(`Export: ${e instanceof Error ? e.message : 'Fehler'}`)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div
      className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm"
      role="dialog"
      aria-labelledby="export-modal-title"
    >
      <div className="fancy-modal w-full max-w-md relative">
        <button
          type="button"
          onClick={onClose}
          aria-label="Schließen"
          className="absolute top-4 right-4 w-8 h-8 rounded-full border border-white/10 bg-black/30
            flex items-center justify-center text-slate-400 hover:text-white hover:bg-white/10 transition-all"
        >
          <X className="w-4 h-4" strokeWidth={2} />
        </button>

        <div className="keynote-kicker mb-2 pr-10">
          <Download className="w-4 h-4" />
          Export
        </div>
        <h3 id="export-modal-title" className="text-xl font-bold text-white pr-10">
          Auswahl exportieren
        </h3>
        <p className="text-sm text-slate-400 mt-2 mb-1">
          Du exportierst{' '}
          <span className="text-brand-200 font-semibold tabular-nums">{count.toLocaleString('de-DE')}</span>
          {' '}ausgewählte Lead{count === 1 ? '' : 's'}
          {format === 'csv' ? ' als CSV' : ' als Excel'}
          {isGroupScope ? ' aus dem Ordner' : ' aus der Filterliste'}.
        </p>
        <p className="text-xs text-slate-500 mb-1">
          {scopeLabel}
          {' · '}
          {totalInScope.toLocaleString('de-DE')}
          {isGroupScope ? ' Leads im Ordner' : ' Treffer gesamt'}
          {count !== totalInScope && (
            <> · Auswahl: {count.toLocaleString('de-DE')}</>
          )}
        </p>
        {selectionCapped && (
          <p className="text-xs text-amber-300/90 mb-1">Maximal 60.000 Leads pro Export. Weitere Treffer sind nicht ausgewählt.</p>
        )}
        {emailHint && (
          <p className="text-xs text-slate-500 mb-4">{emailHint}</p>
        )}
        {!emailHint && <div className="mb-4" />}
        <p className="text-xs text-slate-600 mb-5">
          Nur markierte Zeilen in der Tabelle — nicht der gesamte Filter.
        </p>

        <p className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold mb-2">
          Format
        </p>
        <div className="flex gap-2 mb-8">
          <button
            type="button"
            onClick={() => setFormat('csv')}
            className={`flex-1 flex items-center justify-center gap-2 px-4 py-3 rounded-xl text-sm font-medium border transition-all ${
              format === 'csv'
                ? 'border-brand-500/50 bg-brand-500/15 text-brand-200'
                : 'border-slate-700 text-slate-400 hover:border-slate-600'
            }`}
          >
            <Download className="w-4 h-4" />
            CSV
          </button>
          <button
            type="button"
            onClick={() => setFormat('xlsx')}
            className={`flex-1 flex items-center justify-center gap-2 px-4 py-3 rounded-xl text-sm font-medium border transition-all ${
              format === 'xlsx'
                ? 'border-brand-500/50 bg-brand-500/15 text-brand-200'
                : 'border-slate-700 text-slate-400 hover:border-slate-600'
            }`}
          >
            <FileSpreadsheet className="w-4 h-4" />
            Excel
          </button>
        </div>

        <div className="flex gap-2 justify-end">
          <button type="button" className="btn-secondary text-sm" disabled={busy} onClick={onClose}>
            Abbrechen
          </button>
          <button
            type="button"
            className="btn-primary text-sm flex items-center gap-2"
            disabled={busy || count === 0}
            onClick={run}
          >
            {format === 'csv' ? (
              <Download className={`w-4 h-4 ${busy ? 'animate-pulse' : ''}`} />
            ) : (
              <FileSpreadsheet className={`w-4 h-4 ${busy ? 'animate-pulse' : ''}`} />
            )}
            {busy
              ? 'Lädt…'
              : format === 'csv'
                ? `${count} als CSV`
                : `${count} als Excel`}
          </button>
        </div>
      </div>
    </div>
  )
}
