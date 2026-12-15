import { useEffect, useMemo, useState } from 'react'
import { createPortal } from 'react-dom'
import { List, Search, Trash2, X } from 'lucide-react'
import type { Lead } from '../lib/api'

function leadRecipientEmail(lead: Lead): string {
  return lead.contact_email || lead.email || ''
}

function recipientDisplayName(lead: Lead): string {
  return lead.contact_name || lead.geschaeftsfuehrer || lead.company_name || `Lead #${lead.id}`
}

function matchesFilter(lead: Lead, query: string): boolean {
  if (!query) return true
  const hay = [
    lead.company_name,
    lead.contact_name,
    lead.geschaeftsfuehrer,
    lead.email,
    lead.contact_email,
    String(lead.id),
  ]
    .filter(Boolean)
    .join(' ')
    .toLowerCase()
  return hay.includes(query)
}

type Props = {
  open: boolean
  onClose: () => void
  selectedLeadIds: number[]
  selectedLeads: Lead[]
  onRemove: (id: number) => void
  onClearAll: () => void
}

export default function CampaignRecipientsModal({
  open,
  onClose,
  selectedLeadIds,
  selectedLeads,
  onRemove,
  onClearAll,
}: Props) {
  const [filter, setFilter] = useState('')

  useEffect(() => {
    if (!open) setFilter('')
  }, [open])

  const loadedIds = useMemo(() => new Set(selectedLeads.map(l => l.id)), [selectedLeads])

  const filteredLeads = useMemo(() => {
    const q = filter.trim().toLowerCase()
    return selectedLeads.filter(l => matchesFilter(l, q))
  }, [filter, selectedLeads])

  const pendingIds = useMemo(
    () => selectedLeadIds.filter(id => !loadedIds.has(id)),
    [loadedIds, selectedLeadIds],
  )

  const pendingVisible = useMemo(() => {
    const q = filter.trim().toLowerCase()
    if (!q) return pendingIds
    return pendingIds.filter(id => String(id).includes(q) || `lead #${id}`.includes(q))
  }, [filter, pendingIds])

  const shownCount = filteredLeads.length + pendingVisible.length
  const stillLoading = selectedLeads.length < selectedLeadIds.length

  if (!open) return null

  return createPortal(
    <div
      className="fixed inset-0 z-[200] flex items-center justify-center px-4 py-6 pt-20 sm:pt-24 pb-8 bg-black/60 backdrop-blur-sm"
      role="dialog"
      aria-labelledby="recipients-modal-title"
      onClick={e => {
        if (e.target === e.currentTarget) onClose()
      }}
    >
      <div className="fancy-modal w-full max-w-3xl relative max-h-[calc(100vh-7rem)] flex flex-col">
        <button
          type="button"
          onClick={onClose}
          aria-label="Schließen"
          className="absolute top-4 right-4 w-8 h-8 rounded-full border border-white/10 bg-black/30
            flex items-center justify-center text-slate-400 hover:text-white hover:bg-white/10 transition-all z-10"
        >
          <X className="w-4 h-4" strokeWidth={2} />
        </button>

        <div className="keynote-kicker mb-2 pr-10">
          <List className="w-4 h-4" />
          Empfängerliste
        </div>
        <h3 id="recipients-modal-title" className="text-xl font-bold text-white pr-10">
          {selectedLeadIds.length.toLocaleString('de-DE')} Empfänger
        </h3>
        <p className="text-sm text-slate-400 mt-2 mb-4">
          Alle Kontakte dieser Kampagne — filtern, prüfen oder einzeln entfernen.
        </p>

        <div className="relative mb-3">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500 pointer-events-none" />
          <input
            className="input w-full pl-9 text-sm"
            placeholder="Filtern nach Name, Firma oder E-Mail…"
            value={filter}
            onChange={e => setFilter(e.target.value)}
            autoFocus
          />
        </div>

        <p className="text-[11px] text-slate-500 mb-2">
          {filter.trim()
            ? `${shownCount.toLocaleString('de-DE')} von ${selectedLeadIds.length.toLocaleString('de-DE')} angezeigt`
            : `${selectedLeadIds.length.toLocaleString('de-DE')} in der Liste`}
          {stillLoading && ' · Liste wird noch geladen…'}
        </p>

        <div className="flex-1 min-h-0 overflow-y-auto rounded-xl border border-slate-800/80 bg-slate-950/40">
          {shownCount === 0 ? (
            <p className="text-sm text-slate-500 text-center py-12 px-4">
              Kein Empfänger passt zum Filter.
            </p>
          ) : (
            <ul className="divide-y divide-slate-800/60">
              {filteredLeads.map(lead => {
                const email = leadRecipientEmail(lead)
                return (
                  <li
                    key={lead.id}
                    className="flex items-center gap-3 px-4 py-3 hover:bg-slate-900/50 group"
                  >
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-slate-100 truncate">
                        {recipientDisplayName(lead)}
                      </p>
                      <p className="text-xs text-slate-500 truncate mt-0.5">
                        {lead.company_name && lead.company_name !== recipientDisplayName(lead)
                          ? `${lead.company_name} · `
                          : ''}
                        {email || 'Keine E-Mail'}
                      </p>
                    </div>
                    <button
                      type="button"
                      className="shrink-0 p-2 rounded-lg text-slate-500 hover:text-red-300 hover:bg-red-500/10 opacity-70 group-hover:opacity-100 transition-all"
                      aria-label={`${recipientDisplayName(lead)} entfernen`}
                      onClick={() => onRemove(lead.id)}
                    >
                      <X className="w-4 h-4" />
                    </button>
                  </li>
                )
              })}
              {pendingVisible.map(id => (
                <li
                  key={`pending-${id}`}
                  className="flex items-center gap-3 px-4 py-3 text-slate-500"
                >
                  <div className="flex-1 min-w-0">
                    <p className="text-sm truncate">Lead #{id}</p>
                    <p className="text-xs mt-0.5">Wird geladen…</p>
                  </div>
                  <button
                    type="button"
                    className="shrink-0 p-2 rounded-lg text-slate-500 hover:text-red-300 hover:bg-red-500/10"
                    aria-label={`Lead #${id} entfernen`}
                    onClick={() => onRemove(id)}
                  >
                    <X className="w-4 h-4" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="flex flex-wrap justify-between items-center gap-2 mt-4 pt-2 border-t border-slate-800/60">
          <button
            type="button"
            className="text-sm py-2 px-3 flex items-center gap-1.5 rounded-lg border border-red-500/30 text-red-300 hover:bg-red-500/10 transition-colors"
            onClick={() => {
              onClearAll()
              onClose()
            }}
          >
            <Trash2 className="w-4 h-4" />
            Alle löschen
          </button>
          <button type="button" className="btn-secondary text-sm" onClick={onClose}>
            Schließen
          </button>
        </div>
      </div>
    </div>,
    document.body,
  )
}
