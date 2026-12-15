import { useCallback, useEffect, useState } from 'react'
import { Archive, Loader2, RotateCcw, Search, Trash2 } from 'lucide-react'
import { api, Lead } from '../lib/api'

type Props = {
  onCountChange?: (count: number) => void
}

export default function LostLeadsArchive({ onCountChange }: Props) {
  const [items, setItems] = useState<Lead[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [totalPages, setTotalPages] = useState(1)
  const [search, setSearch] = useState('')
  const [searchDraft, setSearchDraft] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [selected, setSelected] = useState<Set<number>>(new Set())
  const [message, setMessage] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    setMessage(null)
    try {
      const res = await api.getArchivedLeads({ page, search: search || undefined })
      setItems(res.items)
      setTotal(res.total)
      setTotalPages(res.total_pages)
      onCountChange?.(res.total)
      setSelected(prev => {
        const next = new Set<number>()
        for (const id of prev) {
          if (res.items.some(l => l.id === id)) next.add(id)
        }
        return next
      })
    } catch (e) {
      setMessage(e instanceof Error ? e.message : 'Archiv konnte nicht geladen werden')
      setItems([])
      onCountChange?.(0)
    } finally {
      setLoading(false)
    }
  }, [page, search, onCountChange])

  useEffect(() => { void load() }, [load])

  const toggle = (id: number) => {
    setSelected(prev => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const toggleAll = () => {
    if (selected.size === items.length) setSelected(new Set())
    else setSelected(new Set(items.map(l => l.id)))
  }

  const deleteIds = async (ids: number[]) => {
    if (!ids.length) return
    if (!window.confirm(
      ids.length === 1
        ? 'Diesen Lead endgültig löschen?'
        : `${ids.length} Leads endgültig löschen?`,
    )) return
    setBusy(true)
    try {
      await api.deleteArchivedLeads(ids)
      setMessage(`${ids.length} Lead(s) gelöscht.`)
      await load()
    } catch (e) {
      setMessage(e instanceof Error ? e.message : 'Löschen fehlgeschlagen')
    } finally {
      setBusy(false)
    }
  }

  const restore = async (lead: Lead) => {
    setBusy(true)
    try {
      await api.updateLead(lead.id, { status: 'qualified' })
      setMessage(`${lead.company_name} wieder in Qualifiziert.`)
      await load()
    } catch (e) {
      setMessage(e instanceof Error ? e.message : 'Wiederherstellen fehlgeschlagen')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-4">
      <p className="text-sm text-slate-400 leading-relaxed">
        Leads mit Status <span className="text-slate-300">Verloren</span> aus dem Vertrieb landen hier.
        Sie erscheinen nicht mehr in der Lead-Datenbank oder im Sales Hub. Endgültiges Löschen nur hier möglich.
      </p>

      <div className="flex flex-col sm:flex-row gap-2">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
          <input
            className="input pl-9"
            placeholder="Firma, E-Mail, Stadt…"
            value={searchDraft}
            onChange={e => setSearchDraft(e.target.value)}
            onKeyDown={e => {
              if (e.key === 'Enter') {
                setPage(1)
                setSearch(searchDraft.trim())
              }
            }}
          />
        </div>
        <button
          type="button"
          className="btn-secondary text-sm"
          onClick={() => { setPage(1); setSearch(searchDraft.trim()) }}
        >
          Suchen
        </button>
        {selected.size > 0 && (
          <button
            type="button"
            className="btn-secondary text-sm text-red-300 border-red-500/30 hover:border-red-500/50 flex items-center gap-2"
            disabled={busy}
            onClick={() => void deleteIds([...selected])}
          >
            <Trash2 className="w-4 h-4" />
            {selected.size} löschen
          </button>
        )}
      </div>

      {message && (
        <p className="text-xs text-slate-400 border border-slate-800/80 rounded-lg px-3 py-2 bg-slate-900/50">
          {message}
        </p>
      )}

      {loading ? (
        <div className="flex justify-center py-12 text-slate-500">
          <Loader2 className="w-6 h-6 animate-spin text-brand-400" />
        </div>
      ) : items.length === 0 ? (
        <div className="text-center py-12 rounded-xl border border-dashed border-slate-800/80">
          <Archive className="w-8 h-8 text-slate-600 mx-auto mb-2" />
          <p className="text-sm text-slate-500">Keine verlorenen Leads im Archiv.</p>
        </div>
      ) : (
        <>
          <div className="rounded-xl border border-slate-800/80 overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-[10px] uppercase tracking-wider text-slate-500 bg-slate-900/80">
                  <th className="p-3 w-10">
                    <input
                      type="checkbox"
                      checked={selected.size === items.length && items.length > 0}
                      onChange={toggleAll}
                      aria-label="Alle auswählen"
                    />
                  </th>
                  <th className="p-3 font-medium">Unternehmen</th>
                  <th className="p-3 font-medium hidden sm:table-cell">Kontakt</th>
                  <th className="p-3 font-medium hidden md:table-cell">Archiviert</th>
                  <th className="p-3 w-24" />
                </tr>
              </thead>
              <tbody>
                {items.map(lead => (
                  <tr key={lead.id} className="border-t border-slate-800/60 hover:bg-slate-900/40">
                    <td className="p-3">
                      <input
                        type="checkbox"
                        checked={selected.has(lead.id)}
                        onChange={() => toggle(lead.id)}
                        aria-label={`${lead.company_name} auswählen`}
                      />
                    </td>
                    <td className="p-3">
                      <p className="font-medium text-slate-200 truncate max-w-[200px]">{lead.company_name}</p>
                      {lead.city && <p className="text-[10px] text-slate-500">{lead.city}</p>}
                    </td>
                    <td className="p-3 hidden sm:table-cell text-slate-400 truncate max-w-[180px]">
                      {lead.email || lead.contact_email || '—'}
                    </td>
                    <td className="p-3 hidden md:table-cell text-slate-500 text-xs whitespace-nowrap">
                      {lead.archived_at
                        ? new Date(lead.archived_at).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' })
                        : '—'}
                    </td>
                    <td className="p-3">
                      <div className="flex items-center justify-end gap-1">
                        <button
                          type="button"
                          title="Wiederherstellen"
                          className="p-1.5 rounded-lg text-slate-500 hover:text-brand-300 hover:bg-brand-500/10"
                          disabled={busy}
                          onClick={() => void restore(lead)}
                        >
                          <RotateCcw className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          title="Endgültig löschen"
                          className="p-1.5 rounded-lg text-slate-500 hover:text-red-300 hover:bg-red-500/10"
                          disabled={busy}
                          onClick={() => void deleteIds([lead.id])}
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {totalPages > 1 && (
            <div className="flex items-center justify-between text-xs text-slate-500">
              <span>{total} im Archiv</span>
              <div className="flex gap-2">
                <button
                  type="button"
                  className="btn-secondary px-2 py-1"
                  disabled={page <= 1}
                  onClick={() => setPage(p => p - 1)}
                >
                  Zurück
                </button>
                <span className="py-1">{page} / {totalPages}</span>
                <button
                  type="button"
                  className="btn-secondary px-2 py-1"
                  disabled={page >= totalPages}
                  onClick={() => setPage(p => p + 1)}
                >
                  Weiter
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}
