import { useCallback, useEffect, useState } from 'react'
import {
  AlertTriangle, ChevronDown, ChevronUp, Link2, Loader2, Search, Trash2, UserPlus, X,
} from 'lucide-react'
import { api, InboundUnmatchedItem, Lead } from '../../lib/api'
import { notifyApiError, notifySuccess } from '../../lib/notify'

type Props = {
  onAssigned?: () => void
}

export default function InboundUnmatchedInbox({ onAssigned }: Props) {
  const [items, setItems] = useState<InboundUnmatchedItem[]>([])
  const [loading, setLoading] = useState(true)
  const [expanded, setExpanded] = useState(true)
  const [activeId, setActiveId] = useState<number | null>(null)
  const [search, setSearch] = useState('')
  const [leadResults, setLeadResults] = useState<Lead[]>([])
  const [searching, setSearching] = useState(false)
  const [assigning, setAssigning] = useState(false)
  const [expandedBody, setExpandedBody] = useState<Record<number, boolean>>({})

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const rows = await api.getInboundUnmatched()
      setItems(rows)
      if (activeId && !rows.some(r => r.id === activeId)) {
        setActiveId(null)
        setLeadResults([])
      }
    } catch (e) {
      notifyApiError(e, 'Unzugeordnete Antworten konnten nicht geladen werden')
    } finally {
      setLoading(false)
    }
  }, [activeId])

  useEffect(() => {
    void load()
  }, [load])

  const active = items.find(i => i.id === activeId) ?? null

  const runSearch = async (q: string) => {
    setSearch(q)
    if (q.trim().length < 2) {
      setLeadResults([])
      return
    }
    setSearching(true)
    try {
      const res = await api.getLeads({
        search: q.trim(),
        page: 1,
        page_size: 8,
        has_email: true,
      })
      setLeadResults(res.items)
    } catch {
      setLeadResults([])
    } finally {
      setSearching(false)
    }
  }

  const assignTo = async (leadId: number) => {
    if (!active) return
    setAssigning(true)
    try {
      const res = await api.assignInboundUnmatched(active.id, { lead_id: leadId })
      notifySuccess(`${res.company_name} → Gewartet (${res.message})`)
      setActiveId(null)
      setSearch('')
      setLeadResults([])
      await load()
      onAssigned?.()
    } catch (e) {
      notifyApiError(e, 'Zuordnung fehlgeschlagen')
    } finally {
      setAssigning(false)
    }
  }

  const dismiss = async (id: number) => {
    if (!confirm('Eintrag wirklich verwerfen? Die Mail wird gelöscht (nicht wiederherstellbar).')) return
    try {
      await api.dismissInboundUnmatched(id)
      notifySuccess('Eintrag entfernt')
      if (activeId === id) setActiveId(null)
      await load()
    } catch (e) {
      notifyApiError(e, 'Löschen fehlgeschlagen')
    }
  }

  if (!loading && items.length === 0) return null

  return (
    <div className="rounded-2xl border border-red-500/25 bg-red-500/[0.04] mb-6 overflow-hidden">
      <button
        type="button"
        className="w-full flex items-center justify-between gap-3 p-4 sm:p-5 text-left hover:bg-red-500/[0.03] transition-colors"
        onClick={() => setExpanded(v => !v)}
      >
        <div className="flex items-center gap-3 min-w-0">
          <div className="w-10 h-10 rounded-xl bg-red-500/15 flex items-center justify-center shrink-0">
            <AlertTriangle className="w-5 h-5 text-red-400" />
          </div>
          <div>
            <h3 className="font-semibold text-sm text-slate-100">
              Unzugeordnete Antworten
              {items.length > 0 && (
                <span className="ml-2 text-red-400 tabular-nums">({items.length})</span>
              )}
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Kein Lead erkannt — manuell zuordnen, damit nichts verloren geht
            </p>
          </div>
        </div>
        {expanded ? <ChevronUp className="w-5 h-5 text-slate-500" /> : <ChevronDown className="w-5 h-5 text-slate-500" />}
      </button>

      {expanded && (
        <div className="px-4 sm:px-5 pb-5 border-t border-red-500/15">
          {loading ? (
            <div className="flex justify-center py-8">
              <Loader2 className="w-6 h-6 animate-spin text-red-400" />
            </div>
          ) : (
            <div className="grid gap-4 lg:grid-cols-2 mt-4">
              <div className="space-y-2 max-h-[320px] overflow-y-auto pr-1">
                {items.map(item => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => {
                      setActiveId(item.id)
                      setSearch(item.from_email.split('@')[0] || '')
                      void runSearch(item.from_email.split('@')[0] || item.from_email)
                    }}
                    className={`w-full text-left rounded-xl border px-3 py-2.5 transition-colors ${
                      activeId === item.id
                        ? 'border-red-500/40 bg-red-500/10'
                        : 'border-slate-800/80 bg-slate-950/40 hover:border-slate-700'
                    }`}
                  >
                    <p className="text-xs font-medium text-slate-200 truncate">
                      {item.subject || '(Kein Betreff)'}
                    </p>
                    <p className="text-[10px] text-slate-500 mt-0.5">{item.from_email}</p>
                    <p className="text-[10px] text-slate-600 mt-1">
                      {new Date(item.received_at || item.created_at).toLocaleString('de-DE')}
                    </p>
                  </button>
                ))}
              </div>

              <div className="rounded-xl border border-slate-800/80 bg-slate-950/50 p-4 min-h-[200px]">
                {!active ? (
                  <p className="text-xs text-slate-600 text-center py-12">
                    Links eine Mail wählen, dann Lead suchen und zuordnen
                  </p>
                ) : (
                  <>
                    <div className="flex items-start justify-between gap-2 mb-3">
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-slate-200">{active.subject || 'Antwort'}</p>
                        <p className="text-[10px] text-slate-500">{active.from_email}</p>
                        {active.to_emails?.length > 0 && (
                          <p className="text-[10px] text-slate-600 mt-1">
                            An: {active.to_emails.join(', ')}
                          </p>
                        )}
                      </div>
                      <button
                        type="button"
                        className="p-1.5 rounded-lg hover:bg-slate-800 text-slate-500"
                        title="Verwerfen"
                        onClick={() => dismiss(active.id)}
                      >
                        <Trash2 className="w-4 h-4 text-red-400/80" />
                      </button>
                    </div>

                    <button
                      type="button"
                      className="text-[10px] text-brand-400 mb-2 flex items-center gap-1"
                      onClick={() =>
                        setExpandedBody(prev => ({ ...prev, [active.id]: !prev[active.id] }))
                      }
                    >
                      {expandedBody[active.id] ? (
                        <>
                          <ChevronUp className="w-3 h-3" /> Antwort ausblenden
                        </>
                      ) : (
                        <>
                          <ChevronDown className="w-3 h-3" /> Antwort anzeigen
                        </>
                      )}
                    </button>
                    {expandedBody[active.id] && (
                      <p className="text-xs text-slate-400 leading-relaxed whitespace-pre-wrap mb-4 max-h-32 overflow-y-auto border border-slate-800/60 rounded-lg p-2 bg-slate-900/40">
                        {active.body_text || active.body_preview || '(Kein Text)'}
                      </p>
                    )}

                    <label className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold block mb-1.5">
                      Lead zuordnen
                    </label>
                    <div className="relative">
                      <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
                      <input
                        className="input text-sm pl-9 w-full"
                        placeholder="Firma, Name oder E-Mail …"
                        value={search}
                        onChange={e => void runSearch(e.target.value)}
                      />
                      {searching && (
                        <Loader2 className="w-4 h-4 absolute right-3 top-1/2 -translate-y-1/2 animate-spin text-slate-500" />
                      )}
                    </div>

                    <div className="mt-2 space-y-1 max-h-[140px] overflow-y-auto">
                      {leadResults.length === 0 && search.trim().length >= 2 && !searching && (
                        <p className="text-[10px] text-slate-600 py-2">Kein Lead gefunden</p>
                      )}
                      {leadResults.map(lead => (
                        <button
                          key={lead.id}
                          type="button"
                          disabled={assigning}
                          onClick={() => assignTo(lead.id)}
                          className="w-full flex items-center gap-2 text-left px-2.5 py-2 rounded-lg hover:bg-brand-500/10 border border-transparent hover:border-brand-500/20 transition-colors disabled:opacity-50"
                        >
                          <UserPlus className="w-3.5 h-3.5 text-brand-400 shrink-0" />
                          <div className="min-w-0 flex-1">
                            <p className="text-xs font-medium text-slate-200 truncate">{lead.company_name}</p>
                            <p className="text-[10px] text-slate-500 truncate">
                              {lead.contact_email || lead.email || '—'}
                            </p>
                          </div>
                          <Link2 className="w-3 h-3 text-slate-600 shrink-0" />
                        </button>
                      ))}
                    </div>

                    {assigning && (
                      <p className="text-[10px] text-brand-400 mt-3 flex items-center gap-1">
                        <Loader2 className="w-3 h-3 animate-spin" /> Wird zugeordnet …
                      </p>
                    )}

                    <button
                      type="button"
                      className="mt-3 text-[10px] text-slate-500 hover:text-slate-400 flex items-center gap-1"
                      onClick={() => {
                        setActiveId(null)
                        setLeadResults([])
                      }}
                    >
                      <X className="w-3 h-3" /> Abbrechen
                    </button>
                  </>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
