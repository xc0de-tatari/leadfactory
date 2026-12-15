import { useEffect, useRef } from 'react'
import { Loader2 } from 'lucide-react'

type StatusProps = {
  selectedCount: number
  totalInScope: number
  scopeLabel: string
  isGroupScope: boolean
  selectionCapped?: boolean
  onClearSelection: () => void
}

export function LeadSelectionStatus({
  selectedCount,
  totalInScope,
  scopeLabel,
  isGroupScope,
  selectionCapped,
  onClearSelection,
}: StatusProps) {
  if (selectedCount === 0) return null

  return (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-1 mb-3 px-4 py-2.5 rounded-xl border border-brand-500/20 bg-brand-500/5 text-sm">
      <span className="font-semibold text-brand-200 tabular-nums">
        {selectedCount.toLocaleString('de-DE')} ausgewählt
      </span>
      <span className="text-slate-400">
        {isGroupScope
          ? `· ${scopeLabel} (${totalInScope.toLocaleString('de-DE')} im Ordner)`
          : `· ${scopeLabel} (${totalInScope.toLocaleString('de-DE')} Treffer)`}
      </span>
      {selectionCapped && (
        <span className="text-xs text-amber-300/90">· max. 10.000 (von mehr Treffern)</span>
      )}
      <button
        type="button"
        className="text-xs text-slate-500 hover:text-white ml-auto"
        onClick={onClearSelection}
      >
        Auswahl löschen
      </button>
    </div>
  )
}

type HeaderProps = {
  pageCount: number
  totalInScope: number
  pageFullySelected: boolean
  pagePartiallySelected: boolean
  allInScopeSelected: boolean
  selectAllLoading: boolean
  onTogglePage: () => void
  onSelectAllInScope: () => void
}

export function LeadTableSelectHeader({
  pageCount,
  totalInScope,
  pageFullySelected,
  pagePartiallySelected,
  allInScopeSelected,
  selectAllLoading,
  onTogglePage,
  onSelectAllInScope,
}: HeaderProps) {
  const pageCheckboxRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (pageCheckboxRef.current) {
      pageCheckboxRef.current.indeterminate = pagePartiallySelected && !pageFullySelected
    }
  }, [pagePartiallySelected, pageFullySelected])

  const showPageOption = pageCount > 0
  const showAllOption = totalInScope > 0

  return (
    <div className="flex flex-col items-start gap-1.5 py-0.5 min-w-[6.5rem]">
      {showPageOption && (
        <label className="flex items-center gap-2 cursor-pointer text-[11px] font-medium text-slate-400 hover:text-slate-200 transition-colors whitespace-nowrap">
          <input
            ref={pageCheckboxRef}
            type="checkbox"
            className="rounded border-slate-600 bg-slate-800 text-brand-500"
            checked={pageFullySelected}
            onChange={onTogglePage}
            aria-label={`Seite mit ${pageCount} Leads`}
          />
          Seite ({pageCount})
        </label>
      )}
      {showAllOption && (
        <button
          type="button"
          disabled={selectAllLoading}
          onClick={onSelectAllInScope}
          className={`flex items-center gap-1.5 text-[11px] font-medium whitespace-nowrap transition-colors pl-5 ${
            allInScopeSelected
              ? 'text-brand-200'
              : 'text-brand-400/90 hover:text-brand-200'
          } disabled:opacity-50`}
          title={
            allInScopeSelected
              ? 'Gesamte Auswahl aufheben'
              : `Alle ${totalInScope.toLocaleString('de-DE')} in diesem Kontext auswählen`
          }
        >
          {selectAllLoading ? (
            <Loader2 className="w-3 h-3 animate-spin" />
          ) : null}
          {allInScopeSelected ? 'Alle abwählen' : `Alle (${totalInScope.toLocaleString('de-DE')})`}
        </button>
      )}
    </div>
  )
}
