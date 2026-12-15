import { useCallback, useEffect, useState } from 'react'
import { Loader2, RefreshCw } from 'lucide-react'
import { api, type AuditLogItem } from '../../lib/api'
import { notifyApiError } from '../../lib/notify'

const ACTION_LABELS: Record<string, string> = {
  'lead.delete': 'Lead gelöscht',
  'lead.export_prepare': 'Export vorbereitet',
  'lead.archive_purge': 'Archiv bereinigt',
  'lead_group.delete': 'Ordner gelöscht',
}

function formatAction(action: string) {
  return ACTION_LABELS[action] ?? action
}

function formatTime(iso: string) {
  try {
    return new Date(iso).toLocaleString('de-DE', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return iso
  }
}

type Props = {
  active: boolean
}

export default function WorkspaceAuditSection({ active }: Props) {
  const [items, setItems] = useState<AuditLogItem[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(false)
  const [loaded, setLoaded] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.getAuditLogs({ limit: 80 })
      setItems(res.items)
      setTotal(res.total)
      setLoaded(true)
    } catch (e) {
      notifyApiError(e, 'Audit-Log konnte nicht geladen werden')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (active && !loaded) load()
  }, [active, loaded, load])

  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-300">Audit-Log</h3>
          <p className="text-xs text-slate-500 mt-1 max-w-lg">
            Nachvollziehbarkeit für Enterprise: Löschungen, Exporte und kritische Aktionen
            mit Zeitstempel und Request-ID.
          </p>
        </div>
        <button
          type="button"
          onClick={load}
          disabled={loading}
          className="btn-secondary text-xs flex items-center gap-1.5 shrink-0"
        >
          {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
          Aktualisieren
        </button>
      </div>

      {loading && !loaded && (
        <div className="flex items-center gap-2 text-slate-500 text-sm py-6">
          <Loader2 className="w-4 h-4 animate-spin" />
          Einträge laden…
        </div>
      )}

      {loaded && items.length === 0 && (
        <p className="text-sm text-slate-500 py-4">Noch keine protokollierten Aktionen.</p>
      )}

      {items.length > 0 && (
        <>
          <p className="text-[11px] text-slate-500">
            {items.length} von {total} Einträgen (neueste zuerst)
          </p>
          <ul className="space-y-2">
            {items.map(row => (
              <li
                key={row.id}
                className="rounded-xl border border-slate-800/80 bg-slate-900/50 px-3 py-2.5 text-sm"
              >
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <span className="font-medium text-slate-200">{row.summary}</span>
                  <time className="text-[11px] text-slate-500 tabular-nums">{formatTime(row.created_at)}</time>
                </div>
                <p className="text-[11px] text-slate-500 mt-1">
                  {formatAction(row.action)}
                  {row.entity_type && (
                    <>
                      {' · '}
                      {row.entity_type}
                      {row.entity_id ? ` #${row.entity_id}` : ''}
                    </>
                  )}
                  {row.request_id && (
                    <span className="font-mono text-slate-600"> · {row.request_id}</span>
                  )}
                </p>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  )
}
