import { useEffect, useRef, useState } from 'react'
import { ChevronDown, FolderPlus, Layers, Plus, Sparkles } from 'lucide-react'
import { LeadGroupSummary } from '../lib/api'

interface LeadGroupTransferMenuProps {
  selectedCount: number
  groups: LeadGroupSummary[]
  onAddToExisting: (groupId: number) => Promise<void>
  onCreateNew: (name: string) => Promise<void>
  disabled?: boolean
  /** Öffnet das Modal „Neue Gruppe“ (z. B. von der Gruppen-Leiste). */
  openNewGroupModal?: boolean
  onNewGroupModalOpened?: () => void
}

export default function LeadGroupTransferMenu({
  selectedCount,
  groups,
  onAddToExisting,
  onCreateNew,
  disabled,
  openNewGroupModal,
  onNewGroupModalOpened,
}: LeadGroupTransferMenuProps) {
  const [open, setOpen] = useState(false)
  const [modalOpen, setModalOpen] = useState(false)
  const [name, setName] = useState('')
  const [busy, setBusy] = useState(false)
  const rootRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (openNewGroupModal) {
      setModalOpen(true)
      onNewGroupModalOpened?.()
    }
  }, [openNewGroupModal, onNewGroupModalOpened])

  useEffect(() => {
    const onDoc = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setOpen(false)
      }
    }
    document.addEventListener('mousedown', onDoc)
    return () => document.removeEventListener('mousedown', onDoc)
  }, [])

  const submitNew = async () => {
    if (!name.trim() || busy) return
    setBusy(true)
    try {
      await onCreateNew(name.trim())
      setName('')
      setModalOpen(false)
      setOpen(false)
    } finally {
      setBusy(false)
    }
  }

  const showModal = modalOpen

  if (selectedCount === 0 && !showModal) return null

  return (
    <div className="relative" ref={rootRef}>
      {selectedCount > 0 && (
      <button
        type="button"
        disabled={disabled || busy}
        onClick={() => setOpen(v => !v)}
        className="flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-medium border border-brand-500/40 bg-gradient-to-r from-brand-500/20 to-brand-600/10 text-brand-100 hover:border-brand-400/60 shadow-lg shadow-brand-500/10 transition-all"
      >
        <Layers className="w-4 h-4" />
        In Gruppe
        <span className="text-[10px] px-1.5 py-0.5 rounded-md bg-brand-500/30 text-brand-200 tabular-nums">
          {selectedCount}
        </span>
        <ChevronDown className={`w-4 h-4 transition-transform ${open ? 'rotate-180' : ''}`} />
      </button>
      )}

      {open && selectedCount > 0 && (
        <div className="absolute right-0 top-full mt-2 z-50 min-w-[260px] rounded-2xl border border-slate-700/80 bg-slate-950/95 backdrop-blur-xl shadow-2xl shadow-black/40 overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-800/80 flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-brand-400" />
            <span className="text-xs font-semibold text-slate-300 uppercase tracking-wider">Ordner</span>
          </div>

          <button
            type="button"
            className="w-full text-left px-4 py-3 flex items-center gap-3 hover:bg-brand-500/10 transition-colors border-b border-slate-800/60"
            onClick={() => {
              setModalOpen(true)
              setOpen(false)
            }}
          >
            <div className="p-2 rounded-lg bg-brand-500/15">
              <FolderPlus className="w-4 h-4 text-brand-300" />
            </div>
            <div>
              <p className="text-sm font-medium text-brand-200">Neue Gruppe</p>
              <p className="text-[10px] text-slate-500">{selectedCount} Lead(s) + aktueller Filter</p>
            </div>
          </button>

          {groups.length > 0 ? (
            <ul className="max-h-48 overflow-y-auto py-1">
              {groups.map(g => (
                <li key={g.id}>
                  <button
                    type="button"
                    disabled={busy}
                    className="w-full text-left px-4 py-2.5 text-sm hover:bg-slate-800/60 flex justify-between gap-2"
                    onClick={async () => {
                      setBusy(true)
                      try {
                        await onAddToExisting(g.id)
                        setOpen(false)
                      } finally {
                        setBusy(false)
                      }
                    }}
                  >
                    <span className="truncate text-slate-200">{g.name}</span>
                    <span className="text-[10px] text-slate-500 shrink-0">{g.stats.total}</span>
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="px-4 py-3 text-xs text-slate-600">Noch keine Gruppe — oben „Neue Gruppe“.</p>
          )}
        </div>
      )}

      {showModal && (
        <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
          <div
            className="w-full max-w-md rounded-2xl border border-brand-500/30 bg-gradient-to-b from-slate-900 to-slate-950 p-6 shadow-2xl"
            role="dialog"
            aria-labelledby="new-group-title"
          >
            <div className="flex items-center gap-2 mb-4">
              <Plus className="w-5 h-5 text-brand-400" />
              <h3 id="new-group-title" className="text-lg font-semibold">Neue Lead-Gruppe</h3>
            </div>
            <p className="text-sm text-slate-400 mb-4">
              {selectedCount > 0 ? (
                <>
                  <strong className="text-slate-200">{selectedCount}</strong> ausgewählte Lead(s) werden übernommen.
                </>
              ) : (
                <>Es werden nur der gespeicherte Filter und ggf. später „Filter → Gruppe“ genutzt.</>
              )}
              {' '}Der aktuelle Filter (Sidebar) wird als Kriterium gespeichert.
            </p>
            <label className="text-xs uppercase tracking-wider text-slate-500">Name</label>
            <input
              className="input mt-1 mb-5"
              autoFocus
              placeholder="z. B. Mainz Datenbank"
              value={name}
              onChange={e => setName(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && submitNew()}
            />
            <div className="flex gap-2 justify-end">
              <button type="button" className="btn-secondary text-sm" onClick={() => setModalOpen(false)}>
                Abbrechen
              </button>
              <button
                type="button"
                className="btn-primary text-sm"
                disabled={!name.trim() || busy}
                onClick={submitNew}
              >
                {busy ? 'Speichert…' : 'Gruppe erstellen'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
