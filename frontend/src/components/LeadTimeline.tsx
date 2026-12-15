import { useEffect, useState } from 'react'
import { Calendar, CheckCircle2, Phone, ListTodo, ArrowRightLeft, MessageSquare } from 'lucide-react'
import { api, SalesActivity } from '../lib/api'

const TYPE_ICONS: Record<string, React.ElementType> = {
  call: Phone,
  note: MessageSquare,
  task_created: ListTodo,
  task_completed: CheckCircle2,
  appointment: Calendar,
  stage_changed: ArrowRightLeft,
}

interface LeadTimelineProps {
  leadId: number
  refreshKey?: number
}

export default function LeadTimeline({ leadId, refreshKey = 0 }: LeadTimelineProps) {
  const [items, setItems] = useState<SalesActivity[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    api.getLeadTimeline(leadId)
      .then(data => { if (!cancelled) setItems(data) })
      .catch(() => { if (!cancelled) setItems([]) })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [leadId, refreshKey])

  if (loading) {
    return <p className="text-sm text-slate-500 py-4">Historie lädt…</p>
  }

  if (items.length === 0) {
    return (
      <p className="text-sm text-slate-500 py-4">
        Noch keine Aktivitäten — Anruf protokollieren oder Aufgabe anlegen.
      </p>
    )
  }

  return (
    <ul className="space-y-3 max-h-64 overflow-y-auto pr-1">
      {items.map(a => {
        const Icon = TYPE_ICONS[a.activity_type] || MessageSquare
        return (
          <li key={a.id} className="flex gap-3 text-sm">
            <div className="p-2 rounded-lg bg-slate-800/80 shrink-0 h-fit">
              <Icon className="w-3.5 h-3.5 text-brand-400" />
            </div>
            <div className="min-w-0">
              <p className="font-medium text-slate-200">{a.title}</p>
              {a.body && <p className="text-slate-500 text-xs mt-0.5">{a.body}</p>}
              <p className="text-[10px] text-slate-600 mt-1">
                {new Date(a.occurred_at).toLocaleString('de-DE')}
              </p>
            </div>
          </li>
        )
      })}
    </ul>
  )
}
