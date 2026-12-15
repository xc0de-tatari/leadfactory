import { useEffect, useState } from 'react'
import { AlertTriangle, FolderOpen, Trash2, X } from 'lucide-react'
import { LeadGroupSummary } from '../lib/api'

export type GroupDeleteMode = 'folder_only' | 'with_leads'

type Props = {
  group: LeadGroupSummary | null
  onClose: () => void
  onConfirm: (mode: GroupDeleteMode) => Promise<void>
}

export default function LeadGroupDeleteModal({ group, onClose, onConfirm }: Props) {
  const [mode, setMode] = useState<GroupDeleteMode>('folder_only')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (group) setMode('folder_only')
  }, [group?.id])

  if (!group) return null

  const total = group.stats.total

  const run = async () => {
    setBusy(true)
    try {
      await onConfirm(mode)
      onClose()
    } catch {
      /* Fehlermeldung setzt die Parent-Komponente */
    } finally {
      setBusy(false)
    }
  }

  return (
    <div
      className="fixed inset-0 z-[70] flex items-center justify-center p-4 bg-black/65 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="fancy-modal w-full max-w-md relative"
        onClick={e => e.stopPropagation()}
        role="dialog"
        aria-labelledby="group-delete-title"
      >
        <button
          type="button"
          onClick={onClose}
          className="absolute top-4 right-4 w-8 h-8 rounded-full border border-white/10 bg-black/30
            flex items-center justify-center text-slate-400 hover:text-white"
          aria-label="Schließen"
        >
          <X className="w-4 h-4" />
        </button>

        <div className="keynote-kicker mb-2 pr-10">
          <FolderOpen className="w-4 h-4" />
          Ordner auflösen
        </div>
        <h3 id="group-delete-title" className="text-xl font-bold text-white pr-8">
          „{group.name}“ löschen?
        </h3>
        <p className="text-sm text-slate-500 mt-2 mb-5">
          {total > 0 ? (
            <>
              <span className="text-slate-300 tabular-nums">{total}</span> Lead{total === 1 ? '' : 's'} in
              diesem Ordner.
            </>
          ) : (
            'Der Ordner ist leer.'
          )}
        </p>

        <div className="space-y-2 mb-6">
          <button
            type="button"
            onClick={() => setMode('folder_only')}
            className={`w-full text-left p-4 rounded-xl border transition-all ${
              mode === 'folder_only'
                ? 'border-brand-500/50 bg-brand-500/10'
                : 'border-slate-700/80 hover:border-slate-600'
            }`}
          >
            <p className="font-medium text-sm text-slate-100">Nur Ordner löschen</p>
            <p className="text-xs text-slate-500 mt-1 leading-relaxed">
              Leads bleiben erhalten und erscheinen wieder unter „Alle“ / Gesamt — ohne Ordner-Zuordnung.
            </p>
          </button>
          <button
            type="button"
            onClick={() => setMode('with_leads')}
            disabled={total === 0}
            className={`w-full text-left p-4 rounded-xl border transition-all ${
              mode === 'with_leads'
                ? 'border-red-500/40 bg-red-500/10'
                : 'border-slate-700/80 hover:border-slate-600'
            } ${total === 0 ? 'opacity-40 cursor-not-allowed' : ''}`}
          >
            <p className="font-medium text-sm text-red-200/90 flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              Ordner und alle Leads löschen
            </p>
            <p className="text-xs text-slate-500 mt-1 leading-relaxed">
              {total > 0
                ? `Alle ${total} Lead${total === 1 ? '' : 's'} in diesem Ordner werden endgültig gelöscht.`
                : 'Keine Leads zum Löschen.'}
            </p>
          </button>
        </div>

        <div className="flex gap-2 justify-end">
          <button type="button" className="btn-secondary text-sm" disabled={busy} onClick={onClose}>
            Abbrechen
          </button>
          <button
            type="button"
            className={`text-sm flex items-center gap-2 px-4 py-2 rounded-xl font-medium transition-all ${
              mode === 'with_leads'
                ? 'bg-red-600/90 hover:bg-red-500 text-white'
                : 'btn-primary'
            }`}
            disabled={busy || (mode === 'with_leads' && total === 0)}
            onClick={run}
          >
            <Trash2 className="w-4 h-4" />
            {busy ? 'Lädt…' : mode === 'with_leads' ? 'Endgültig löschen' : 'Ordner auflösen'}
          </button>
        </div>
      </div>
    </div>
  )
}
