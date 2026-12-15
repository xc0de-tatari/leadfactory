import { useMemo, type ReactNode } from 'react'
import { FolderOpen, Plus, Sparkles, X } from 'lucide-react'
import { LeadGroupSummary } from '../lib/api'

interface LeadGroupStripProps {
  groups: LeadGroupSummary[]
  activeGroupId: number | null
  onSelectGroup: (id: number | null) => void
  onCreateGroup: () => void
  onDeleteGroup?: (group: LeadGroupSummary) => void
  loading?: boolean
}

/** Karten werden schmaler, je mehr Ordner — mit weichen Übergängen. */
function useFolderDensity(count: number) {
  return useMemo(() => {
    const total = count + 1 // + „Alle“
    if (total <= 4) {
      return {
        pad: 'p-3',
        title: 'text-xs',
        kpi: 'text-[9px]',
        icon: 'w-3.5 h-3.5',
        minW: 'min-w-[118px]',
        gap: 'gap-2.5',
        showKpiLabels: true,
      }
    }
    if (total <= 7) {
      return {
        pad: 'p-2.5',
        title: 'text-[11px]',
        kpi: 'text-[8px]',
        icon: 'w-3 h-3',
        minW: 'min-w-[96px]',
        gap: 'gap-2',
        showKpiLabels: true,
      }
    }
    return {
      pad: 'p-2',
      title: 'text-[10px]',
      kpi: 'text-[8px]',
      icon: 'w-3 h-3',
      minW: 'min-w-[80px]',
      gap: 'gap-1.5',
      showKpiLabels: false,
    }
  }, [count])
}

const cardTransition =
  'transition-all duration-200 ease-out motion-reduce:transition-none'

function FolderCard({
  active,
  onClick,
  onDelete,
  density,
  children,
  className = '',
}: {
  active: boolean
  onClick: () => void
  onDelete?: () => void
  density: ReturnType<typeof useFolderDensity>
  children: ReactNode
  className?: string
}) {
  return (
    <div
      className={[
        cardTransition,
        'relative flex-1 basis-0 rounded-2xl border',
        density.minW,
        'max-w-[200px]',
        active
          ? 'border-brand-500/50 bg-gradient-to-br from-brand-500/15 to-slate-900/80 shadow-md shadow-brand-500/10'
          : 'border-slate-800/80 bg-slate-900/40 hover:border-slate-600 hover:bg-slate-900/70',
        className,
      ].join(' ')}
    >
      <button
        type="button"
        onClick={onClick}
        className={`w-full h-full text-left rounded-2xl ${density.pad} active:scale-[0.99]`}
      >
        {children}
      </button>
      {onDelete && (
        <button
          type="button"
          onClick={e => {
            e.stopPropagation()
            onDelete()
          }}
          className="absolute top-1.5 right-1.5 z-10 w-6 h-6 rounded-lg flex items-center justify-center
            text-slate-500/90 bg-slate-950/80 border border-slate-700/60
            hover:text-red-300 hover:border-red-500/30 hover:bg-red-500/10 transition-colors"
          title="Ordner löschen"
          aria-label="Ordner löschen"
        >
          <X className="w-3.5 h-3.5" strokeWidth={2} />
        </button>
      )}
    </div>
  )
}

export default function LeadGroupStrip({
  groups,
  activeGroupId,
  onSelectGroup,
  onCreateGroup,
  onDeleteGroup,
  loading,
}: LeadGroupStripProps) {
  const density = useFolderDensity(groups.length)

  return (
    <div className="mb-6">
      <div className="flex items-center justify-between gap-3 mb-3">
        <div className="flex items-center gap-2">
          <Sparkles className="w-4 h-4 text-brand-400" />
          <h3 className="text-sm font-semibold tracking-wide text-slate-200">Lead-Gruppen</h3>
          <span className="text-[10px] uppercase text-slate-500 tracking-wider">Ordner · Filter</span>
        </div>
        <button type="button" className="btn-secondary text-xs flex items-center gap-1.5" onClick={onCreateGroup}>
          <Plus className="w-3.5 h-3.5" /> Neue Gruppe
        </button>
      </div>

      <div className="rounded-2xl border border-slate-800/70 bg-slate-950/50 p-3 sm:p-3.5">
        <div
          className={`flex w-full ${density.gap} overflow-x-auto scroll-smooth py-0.5 px-0.5`}
          style={{ scrollbarWidth: 'thin' }}
        >
        <FolderCard active={activeGroupId === null} onClick={() => onSelectGroup(null)} density={density}>
          <p className="text-[10px] text-slate-500 uppercase tracking-wider transition-all duration-200">Alle</p>
          <p className={`font-semibold mt-1 ${density.title} transition-all duration-200`}>Gesamt</p>
        </FolderCard>

        {loading && (
          <div className="shrink-0 flex items-center px-4 text-xs text-slate-500 animate-pulse">Lädt…</div>
        )}

        {groups.map(g => (
          <FolderCard
            key={g.id}
            active={activeGroupId === g.id}
            onClick={() => onSelectGroup(g.id)}
            onDelete={onDeleteGroup ? () => onDeleteGroup(g) : undefined}
            density={density}
          >
            <div className="flex items-start justify-between gap-1">
              <FolderOpen
                className={`${density.icon} shrink-0 transition-colors duration-200 ${
                  activeGroupId === g.id ? 'text-brand-400' : 'text-slate-500'
                }`}
              />
              <span className={`${density.kpi} text-slate-600 tabular-nums transition-all duration-200`}>
                {g.stats.total}
              </span>
            </div>
            <p
              className={`font-semibold mt-1.5 truncate ${density.title} transition-all duration-200`}
              title={g.name}
            >
              {g.name}
            </p>
            <div className={`flex ${density.gap} mt-2 ${density.kpi} uppercase tracking-wider transition-all duration-200`}>
              <span className="text-emerald-400/90 tabular-nums">
                {density.showKpiLabels && <span className="text-slate-500 font-normal">Q </span>}
                {g.stats.qualified}
              </span>
              <span className="text-slate-400 tabular-nums">
                {density.showKpiLabels && <span className="text-slate-600 font-normal">NQ </span>}
                {g.stats.not_qualified}
              </span>
            </div>
          </FolderCard>
        ))}

        {!loading && groups.length === 0 && (
          <div className="shrink-0 flex-1 min-w-[180px] px-3 py-2.5 text-xs text-slate-600 border border-dashed border-slate-800 rounded-xl">
            Noch keine Gruppe — Filter setzen, Leads wählen, „In Gruppe“.
          </div>
        )}
        </div>
      </div>
    </div>
  )
}

export function LeadGroupActiveBar({
  groupName,
  onClear,
}: {
  groupName: string
  onClear: () => void
}) {
  return (
    <div className="flex items-center justify-between gap-2 mb-3 px-4 py-2 rounded-xl bg-brand-500/10 border border-brand-500/25 transition-colors duration-200">
      <span className="text-sm text-brand-200">
        Ordner: <strong>{groupName}</strong>
        <span className="text-slate-500 font-normal ml-2">· nur Mitglieder dieser Gruppe</span>
      </span>
      <button
        type="button"
        className="text-xs text-slate-400 hover:text-white flex items-center gap-1 transition-colors duration-150"
        onClick={onClear}
      >
        <X className="w-3.5 h-3.5" /> Alle Leads
      </button>
    </div>
  )
}
