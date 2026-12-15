import { useCallback, useEffect, useMemo, useState } from 'react'
import { createPortal } from 'react-dom'
import {
  CheckSquare, ChevronLeft, ChevronRight, Database, Loader2, Search, Square, X,
} from 'lucide-react'
import { api, type Lead, type LeadFilters } from '../lib/api'

const PAGE_SIZE = 50
const MAX_BULK = 10_000

type Props = {
  open: boolean
  onClose: () => void
  existingLeadIds: number[]
  onAdd: (ids: number[]) => void
}

function leadEmail(lead: Lead): string {
  return lead.contact_email || lead.email || ''
}

const DEFAULT_FILTERS: LeadFilters = {
  has_email: true,
  sort_by: 'lead_score',
  sort_order: 'desc',
}

export default function CampaignDatabasePickerModal({
  open,
  onClose,
  existingLeadIds,
  onAdd,
}: Props) {
  const [filters, setFilters] = useState<LeadFilters>({ ...DEFAULT_FILTERS })
  const [page, setPage] = useState(1)
  const [leads, setLeads] = useState<Lead[]>([])
  const [total, setTotal] = useState(0)
  const [totalPages, setTotalPages] = useState(1)
  const [loading, setLoading] = useState(false)
  const [bulkLoading, setBulkLoading] = useState(false)
  const [checkedIds, setCheckedIds] = useState<Set<number>>(new Set())
  const [bulkCapped, setBulkCapped] = useState(false)
  const [bulkError, setBulkError] = useState<string | null>(null)

  const [bundeslaender, setBundeslaender] = useState<string[]>([])
  const [industries, setIndustries] = useState<string[]>([])
  const [cities, setCities] = useState<string[]>([])

  const existingSet = useMemo(() => new Set(existingLeadIds), [existingLeadIds])

  const filtersForApi = useMemo((): LeadFilters => {
    const { page: _p, page_size: _s, lead_ids: _l, ...rest } = filters
    return { ...rest, page, page_size: PAGE_SIZE }
  }, [filters, page])

  const filtersForBulk = useMemo((): LeadFilters => {
    const { page: _p, page_size: _s, lead_ids: _l, ...rest } = filters
    return rest
  }, [filters])

  const loadMeta = useCallback(async () => {
    try {
      const [bl, ind, ct] = await Promise.all([
        api.getBundeslaender(),
        api.getIndustries(),
        api.getCities(),
      ])
      setBundeslaender(bl)
      setIndustries(ind)
      setCities(ct)
    } catch {
      setBundeslaender([])
      setIndustries([])
      setCities([])
    }
  }, [])

  const loadLeads = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.getLeads(filtersForApi)
      setLeads(res.items)
      setTotal(res.total)
      setTotalPages(res.total_pages)
    } catch {
      setLeads([])
      setTotal(0)
      setTotalPages(1)
    } finally {
      setLoading(false)
    }
  }, [filtersForApi])

  useEffect(() => {
    if (!open) return
    void loadMeta()
    setFilters({ ...DEFAULT_FILTERS })
    setPage(1)
    setCheckedIds(new Set())
    setBulkCapped(false)
    setBulkError(null)
  }, [open, loadMeta])

  useEffect(() => {
    if (!open) return
    const timer = window.setTimeout(() => void loadLeads(), 350)
    return () => window.clearTimeout(timer)
  }, [open, loadLeads])

  useEffect(() => {
    setPage(1)
    setCheckedIds(new Set())
    setBulkCapped(false)
    setBulkError(null)
  }, [
    filters.search,
    filters.bundesland,
    filters.industry,
    filters.city,
    filters.postal_code_prefix,
    filters.min_score,
    filters.status,
  ])

  const updateFilter = <K extends keyof LeadFilters>(key: K, value: LeadFilters[K]) => {
    setFilters(prev => {
      const next = { ...prev }
      if (value === undefined || value === '' || value === null) delete next[key]
      else next[key] = value
      return next
    })
  }

  const toggleId = (id: number) => {
    setCheckedIds(prev => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const pageIds = leads.map(l => l.id)
  const allPageChecked = pageIds.length > 0 && pageIds.every(id => checkedIds.has(id))

  const togglePage = () => {
    setCheckedIds(prev => {
      const next = new Set(prev)
      if (allPageChecked) pageIds.forEach(id => next.delete(id))
      else pageIds.forEach(id => next.add(id))
      return next
    })
  }

  const allMatchingSelected =
    total > 0 &&
    checkedIds.size >= Math.min(total, MAX_BULK) &&
    (bulkCapped || checkedIds.size >= total)

  const selectAllMatching = async () => {
    if (total === 0) return
    if (allMatchingSelected) {
      setCheckedIds(new Set())
      setBulkCapped(false)
      setBulkError(null)
      return
    }
    setBulkLoading(true)
    setBulkError(null)
    try {
      const prep = await api.prepareExport({ filters: filtersForBulk, max_leads: MAX_BULK })
      if (!prep.lead_ids.length) {
        setBulkError('Keine Leads für diese Filter gefunden.')
        return
      }
      setCheckedIds(new Set(prep.lead_ids))
      setBulkCapped(prep.export_count < prep.total_matched)
    } catch (e: unknown) {
      setBulkError(e instanceof Error ? e.message : 'Alle Treffer konnten nicht geladen werden.')
    } finally {
      setBulkLoading(false)
    }
  }

  const handleAdd = () => {
    const newIds = [...checkedIds].filter(id => !existingSet.has(id))
    if (!newIds.length) {
      onClose()
      return
    }
    onAdd(newIds)
    onClose()
  }

  const newInSelection = [...checkedIds].filter(id => !existingSet.has(id)).length
  const alreadyInSelection = checkedIds.size - newInSelection

  if (!open) return null

  return createPortal(
    <div
      className="fixed inset-0 z-[200] flex items-center justify-center px-4 py-6 pt-20 sm:pt-24 pb-8 bg-black/60 backdrop-blur-sm"
      role="dialog"
      aria-labelledby="db-picker-title"
      onClick={e => {
        if (e.target === e.currentTarget) onClose()
      }}
    >
      <div className="fancy-modal w-full max-w-5xl relative max-h-[calc(100vh-7rem)] flex flex-col">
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
          <Database className="w-4 h-4" />
          Datenbank
        </div>
        <h3 id="db-picker-title" className="text-xl font-bold text-white pr-10">
          Empfänger aus deiner Lead-Datenbank
        </h3>
        <p className="text-sm text-slate-400 mt-2 mb-4">
          Filtern, auswählen und mit einem Klick in die Kampagne übernehmen — ohne Gruppe anzulegen.
        </p>

        <div className="flex flex-col lg:flex-row gap-4 flex-1 min-h-0">
          <aside className="lg:w-56 shrink-0 space-y-3 rounded-xl border border-slate-800/80 bg-slate-950/40 p-4">
            <p className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">Filter</p>
            <div>
              <label className="text-[11px] text-slate-500 block mb-1">Suche</label>
              <div className="relative">
                <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-slate-500" />
                <input
                  className="input w-full pl-8 text-sm"
                  placeholder="Firma, Name…"
                  value={filters.search || ''}
                  onChange={e => updateFilter('search', e.target.value || undefined)}
                />
              </div>
            </div>
            <div>
              <label className="text-[11px] text-slate-500 block mb-1">Bundesland</label>
              <select
                className="input w-full text-sm"
                value={filters.bundesland || ''}
                onChange={e => updateFilter('bundesland', e.target.value || undefined)}
              >
                <option value="">Alle</option>
                {bundeslaender.map(b => (
                  <option key={b} value={b}>{b}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-[11px] text-slate-500 block mb-1">Branche</label>
              <select
                className="input w-full text-sm"
                value={filters.industry || ''}
                onChange={e => updateFilter('industry', e.target.value || undefined)}
              >
                <option value="">Alle</option>
                {industries.map(i => (
                  <option key={i} value={i}>{i}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-[11px] text-slate-500 block mb-1">Stadt</label>
              <select
                className="input w-full text-sm"
                value={typeof filters.city === 'string' ? filters.city : ''}
                onChange={e => updateFilter('city', e.target.value || undefined)}
              >
                <option value="">Alle</option>
                {cities.map(c => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-[11px] text-slate-500 block mb-1">PLZ-Präfix</label>
              <input
                className="input w-full text-sm"
                placeholder="z. B. 80"
                maxLength={5}
                value={filters.postal_code_prefix || ''}
                onChange={e => updateFilter('postal_code_prefix', e.target.value || undefined)}
              />
            </div>
            <div>
              <label className="text-[11px] text-slate-500 block mb-1">
                Min. Score: {filters.min_score ?? 0}
              </label>
              <input
                type="range"
                min={0}
                max={100}
                value={filters.min_score ?? 0}
                onChange={e =>
                  updateFilter('min_score', Number(e.target.value) > 0 ? Number(e.target.value) : undefined)
                }
                className="w-full accent-brand-500"
              />
            </div>
            <p className="text-[10px] text-slate-600 pt-1">Nur Leads mit E-Mail-Adresse.</p>
          </aside>

          <div className="flex-1 min-w-0 flex flex-col min-h-0">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
              <p className="text-xs text-slate-400">
                {loading ? 'Lädt…' : (
                  <>
                    <span className="text-slate-200 font-medium">{total.toLocaleString('de-DE')}</span> Treffer
                    {checkedIds.size > 0 && (
                      <> · <span className="text-brand-300">{checkedIds.size.toLocaleString('de-DE')} ausgewählt</span></>
                    )}
                  </>
                )}
              </p>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  className="btn-secondary text-[11px] py-1.5 px-2.5"
                  disabled={loading || leads.length === 0}
                  onClick={togglePage}
                >
                  {allPageChecked ? 'Seite abwählen' : 'Seite auswählen'}
                </button>
                <button
                  type="button"
                  className="btn-secondary text-[11px] py-1.5 px-2.5"
                  disabled={loading || bulkLoading || total === 0}
                  onClick={() => void selectAllMatching()}
                >
                  {bulkLoading
                    ? 'Lädt…'
                    : allMatchingSelected
                      ? 'Alle Treffer abwählen'
                      : `Alle Treffer (max. ${MAX_BULK.toLocaleString('de-DE')})`}
                </button>
              </div>
            </div>
            {bulkError && (
              <p className="text-[11px] text-red-400/90 mb-2">{bulkError}</p>
            )}
            {bulkCapped && (
              <p className="text-[11px] text-amber-400/90 mb-2">
                Mehr als {MAX_BULK.toLocaleString('de-DE')} Treffer — Auswahl auf das Maximum begrenzt.
              </p>
            )}

            <div className="flex-1 min-h-0 overflow-y-auto rounded-xl border border-slate-800/80 bg-slate-950/30">
              {loading && leads.length === 0 ? (
                <div className="flex items-center justify-center py-16 text-slate-500 gap-2">
                  <Loader2 className="w-5 h-5 animate-spin" />
                  Leads werden geladen…
                </div>
              ) : leads.length === 0 ? (
                <p className="text-sm text-slate-500 text-center py-16 px-4">
                  Keine Leads passen zu diesen Filtern.
                </p>
              ) : (
                <table className="w-full text-left text-sm">
                  <thead className="sticky top-0 bg-slate-950/95 border-b border-slate-800/80 z-[1]">
                    <tr>
                      <th className="w-10 px-3 py-2.5" />
                      <th className="px-3 py-2.5 text-[10px] uppercase tracking-wider text-slate-500 font-semibold">
                        Unternehmen
                      </th>
                      <th className="px-3 py-2.5 text-[10px] uppercase tracking-wider text-slate-500 font-semibold hidden sm:table-cell">
                        E-Mail
                      </th>
                      <th className="px-3 py-2.5 text-[10px] uppercase tracking-wider text-slate-500 font-semibold hidden md:table-cell">
                        Ort
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/50">
                    {leads.map(lead => {
                      const checked = checkedIds.has(lead.id)
                      const already = existingSet.has(lead.id)
                      return (
                        <tr
                          key={lead.id}
                          className={`hover:bg-slate-900/50 cursor-pointer ${already ? 'opacity-50' : ''}`}
                          onClick={() => toggleId(lead.id)}
                        >
                          <td className="px-3 py-2.5">
                            {checked ? (
                              <CheckSquare className="w-4 h-4 text-brand-400" />
                            ) : (
                              <Square className="w-4 h-4 text-slate-600" />
                            )}
                          </td>
                          <td className="px-3 py-2.5 min-w-0">
                            <p className="font-medium text-slate-100 truncate">{lead.company_name}</p>
                            {already && (
                              <p className="text-[10px] text-slate-500">Bereits in Empfängerliste</p>
                            )}
                          </td>
                          <td className="px-3 py-2.5 text-xs text-slate-400 truncate hidden sm:table-cell">
                            {leadEmail(lead)}
                          </td>
                          <td className="px-3 py-2.5 text-xs text-slate-500 truncate hidden md:table-cell">
                            {[lead.city, lead.bundesland].filter(Boolean).join(', ') || '–'}
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              )}
            </div>

            {totalPages > 1 && (
              <div className="flex items-center justify-between gap-2 mt-2 text-xs text-slate-500">
                <button
                  type="button"
                  className="btn-secondary py-1.5 px-2 flex items-center gap-1"
                  disabled={page <= 1 || loading}
                  onClick={() => setPage(p => Math.max(1, p - 1))}
                >
                  <ChevronLeft className="w-4 h-4" />
                  Zurück
                </button>
                <span>
                  Seite {page} von {totalPages}
                </span>
                <button
                  type="button"
                  className="btn-secondary py-1.5 px-2 flex items-center gap-1"
                  disabled={page >= totalPages || loading}
                  onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                >
                  Weiter
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 mt-4 pt-4 border-t border-slate-800/60">
          <p className="text-xs text-slate-500">
            {checkedIds.size === 0
              ? 'Leads anklicken oder „Alle Treffer“ wählen'
              : (
                <>
                  {newInSelection.toLocaleString('de-DE')} neu hinzufügen
                  {alreadyInSelection > 0 && (
                    <> · {alreadyInSelection.toLocaleString('de-DE')} schon in der Liste</>
                  )}
                </>
              )}
          </p>
          <div className="flex gap-2">
            <button type="button" className="btn-secondary text-sm" onClick={onClose}>
              Abbrechen
            </button>
            <button
              type="button"
              className="btn-primary text-sm"
              disabled={newInSelection === 0}
              onClick={handleAdd}
            >
              {newInSelection > 0
                ? `${newInSelection.toLocaleString('de-DE')} Empfänger hinzufügen`
                : 'Empfänger hinzufügen'}
            </button>
          </div>
        </div>
      </div>
    </div>,
    document.body,
  )
}
