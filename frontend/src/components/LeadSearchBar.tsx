import { useCallback, useEffect, useRef, useState } from 'react'
import {
  ArrowRight, Building2, Command, Loader2, Mail, MapPin, Search, Sparkles, Target,
} from 'lucide-react'
import { api, Lead, LeadFilters } from '../lib/api'

interface LeadSearchBarProps {
  filters: LeadFilters
  onApplySearch: (query: string) => void
  onSelectLead: (lead: Lead) => void
  loading?: boolean
}

export default function LeadSearchBar({
  filters,
  onApplySearch,
  onSelectLead,
  loading = false,
}: LeadSearchBarProps) {
  const inputRef = useRef<HTMLInputElement>(null)
  const containerRef = useRef<HTMLDivElement>(null)
  const filtersRef = useRef(filters)
  const onApplySearchRef = useRef(onApplySearch)
  filtersRef.current = filters
  onApplySearchRef.current = onApplySearch
  const [query, setQuery] = useState(filters.search || '')
  const [focused, setFocused] = useState(false)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [preview, setPreview] = useState<Lead[]>([])
  const [previewTotal, setPreviewTotal] = useState(0)

  useEffect(() => {
    setQuery(filters.search || '')
  }, [filters.search])

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault()
        inputRef.current?.focus()
      }
      if (e.key === 'Escape') {
        setFocused(false)
        inputRef.current?.blur()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [])

  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setFocused(false)
      }
    }
    document.addEventListener('mousedown', onClick)
    return () => document.removeEventListener('mousedown', onClick)
  }, [])

  const fetchPreview = useCallback(async (term: string) => {
    if (term.trim().length < 2) {
      setPreview([])
      setPreviewTotal(0)
      return
    }
    setPreviewLoading(true)
    try {
      const { search: _, page: __, ...rest } = filtersRef.current
      const res = await api.getLeads({
        ...rest,
        search: term.trim(),
        page: 1,
        page_size: 6,
      })
      setPreview(res.items)
      setPreviewTotal(res.total)
    } catch {
      setPreview([])
      setPreviewTotal(0)
    } finally {
      setPreviewLoading(false)
    }
  }, [])

  useEffect(() => {
    const trimmed = query.trim()
    const timer = window.setTimeout(() => {
      void fetchPreview(query)
      // Vorschau sofort; volle Liste nur bei Enter oder längerer Pause (weniger API-Last)
      if (trimmed.length >= 2) {
        onApplySearchRef.current(trimmed)
      } else if (trimmed.length === 0 && (filtersRef.current.search || '').length > 0) {
        onApplySearchRef.current('')
      }
    }, trimmed.length >= 2 ? 650 : 0)
    return () => window.clearTimeout(timer)
  }, [query, fetchPreview])

  const showDropdown = focused && query.trim().length >= 2

  const submitSearch = () => {
    onApplySearchRef.current(query.trim())
    setFocused(false)
    inputRef.current?.blur()
  }

  return (
    <div ref={containerRef} className="hero-search-wrap w-full">
      <div className={`hero-search ${focused ? 'hero-search-active' : ''}`}>
        <div className="hero-search-inner">
          <span className="hero-search-icon">
            {previewLoading ? (
              <Loader2 className="w-4 h-4 text-brand-400 animate-spin" />
            ) : (
              <Search className="w-4 h-4 text-brand-400" />
            )}
          </span>
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={e => setQuery(e.target.value)}
            onFocus={() => setFocused(true)}
            onKeyDown={e => {
              if (e.key === 'Enter') submitSearch()
            }}
            placeholder="Firma, Kontakt, E-Mail, Stadt…"
            className="hero-search-input"
            aria-label="Leads durchsuchen"
            autoComplete="off"
            spellCheck={false}
          />
          <div className="hero-search-meta hidden sm:flex items-center gap-3 shrink-0">
            <span className="hero-search-kbd">
              <Command className="w-3 h-3" />K
            </span>
            <button
              type="button"
              onClick={submitSearch}
              disabled={loading}
              className="hero-search-go"
              aria-label="Suche starten"
            >
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
        <div className="hero-search-line" aria-hidden="true" />
      </div>

      <p className="hero-search-hint mt-1.5 flex items-center gap-1.5 text-[11px] text-slate-600">
        <Sparkles className="w-3 h-3 text-brand-400" />
        Intelligent search · Kontakte öffnen & später Aktionen setzen
      </p>

      {showDropdown && (
        <div className="hero-search-dropdown">
          <div className="hero-search-dropdown-header">
            <span className="text-xs uppercase tracking-wider text-slate-500">Treffer</span>
            <span className="text-xs font-medium text-brand-400">
              {previewTotal.toLocaleString('de-DE')} in Datenbank
            </span>
          </div>

          {preview.length === 0 && !previewLoading && (
            <p className="px-4 py-6 text-sm text-slate-500 text-center">Keine Leads gefunden</p>
          )}

          <ul className="hero-search-results">
            {preview.map(lead => (
              <li key={lead.id}>
                <button
                  type="button"
                  className="hero-search-result"
                  onClick={() => {
                    onSelectLead(lead)
                    setFocused(false)
                  }}
                >
                  <div className="flex items-start justify-between gap-3 min-w-0">
                    <div className="min-w-0 text-left">
                      <p className="font-medium text-slate-100 truncate flex items-center gap-2">
                        <Building2 className="w-3.5 h-3.5 text-brand-400 shrink-0" />
                        {lead.company_name}
                      </p>
                      <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-0.5 text-xs text-slate-500">
                        {lead.email && (
                          <span className="flex items-center gap-1 truncate max-w-[180px]">
                            <Mail className="w-3 h-3 shrink-0" />
                            {lead.email}
                          </span>
                        )}
                        {(lead.city || lead.bundesland) && (
                          <span className="flex items-center gap-1">
                            <MapPin className="w-3 h-3 shrink-0" />
                            {[lead.city, lead.bundesland].filter(Boolean).join(', ')}
                          </span>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-1 text-brand-400 text-xs font-semibold shrink-0">
                      <Target className="w-3 h-3" />
                      {lead.lead_score.toFixed(0)}
                    </div>
                  </div>
                </button>
              </li>
            ))}
          </ul>

          {previewTotal > preview.length && (
            <button
              type="button"
              className="hero-search-more"
              onClick={submitSearch}
            >
              Alle {previewTotal.toLocaleString('de-DE')} Ergebnisse in Tabelle anzeigen
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      )}
    </div>
  )
}
