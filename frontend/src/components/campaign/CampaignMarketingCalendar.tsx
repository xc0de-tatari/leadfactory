import { useCallback, useEffect, useMemo, useState } from 'react'
import { Calendar, ChevronLeft, ChevronRight, Mail } from 'lucide-react'
import { api, CampaignCalendarItem, EmailCampaign } from '../../lib/api'

function startOfWeek(d: Date, offsetWeeks: number): Date {
  const x = new Date(d)
  const day = x.getDay()
  const diff = day === 0 ? -6 : 1 - day
  x.setDate(x.getDate() + diff + offsetWeeks * 7)
  x.setHours(0, 0, 0, 0)
  return x
}

function statusColor(status: string): string {
  if (status === 'active') return 'border-emerald-500/40 bg-emerald-500/10'
  if (status === 'scheduled') return 'border-brand-500/40 bg-brand-500/10'
  if (status === 'paused') return 'border-amber-500/35 bg-amber-500/10'
  return 'border-slate-600/50 bg-slate-800/40'
}

function statusLabel(status: string): string {
  const m: Record<string, string> = {
    active: 'Aktiv',
    scheduled: 'Geplant',
    draft: 'Entwurf',
    paused: 'Pausiert',
    completed: 'Fertig',
  }
  return m[status] ?? status
}

type Props = {
  campaigns?: EmailCampaign[]
  onOpenCampaign?: (id: number) => void
}

export default function CampaignMarketingCalendar({ campaigns = [], onOpenCampaign }: Props) {
  const [weekOffset, setWeekOffset] = useState(0)
  const [items, setItems] = useState<CampaignCalendarItem[]>([])
  const [loading, setLoading] = useState(true)

  const weekDays = useMemo(() => {
    const start = startOfWeek(new Date(), weekOffset)
    return Array.from({ length: 7 }, (_, i) => {
      const d = new Date(start)
      d.setDate(start.getDate() + i)
      return d
    })
  }, [weekOffset])

  const rangeIso = useMemo(() => {
    const from = weekDays[0]
    const to = new Date(weekDays[6])
    to.setHours(23, 59, 59, 999)
    return { from: from.toISOString(), to: to.toISOString() }
  }, [weekDays])

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.getEmailCampaignCalendar(rangeIso.from, rangeIso.to)
      setItems(res.items)
    } catch {
      setItems([])
    } finally {
      setLoading(false)
    }
  }, [rangeIso.from, rangeIso.to])

  useEffect(() => {
    void load()
  }, [load])

  const byDay = useMemo(() => {
    const map: Record<string, CampaignCalendarItem[]> = {}
    for (const item of items) {
      const raw = item.scheduled_start_at
      const anchor = raw ? new Date(raw) : null
      if (!anchor || Number.isNaN(anchor.getTime())) continue
      const key = anchor.toDateString()
      if (!map[key]) map[key] = []
      map[key].push(item)
    }
    for (const c of campaigns) {
      if (!c.scheduled_start_at) continue
      const anchor = new Date(c.scheduled_start_at)
      const key = anchor.toDateString()
      if (items.some(i => i.id === c.id)) continue
      if (!map[key]) map[key] = []
      map[key].push({
        id: c.id,
        name: c.name,
        status: c.status,
        scheduled_start_at: c.scheduled_start_at,
        scheduled_end_at: c.scheduled_end_at,
        timezone: c.timezone,
        max_per_day: c.max_per_day,
        enrolled: c.stats?.enrolled ?? 0,
        pending_sends: c.stats?.pending ?? 0,
        sent: c.stats?.sent ?? 0,
      })
    }
    return map
  }, [items, campaigns])

  return (
    <div className="fancy-card overflow-hidden">
      <div className="flex items-center justify-between px-5 py-4 border-b border-slate-800/80">
        <div className="flex items-center gap-2 text-sm font-medium text-slate-300">
          <Calendar className="w-4 h-4 text-brand-400" />
          Marketing-Kalender
        </div>
        <div className="flex items-center gap-2">
          <button type="button" onClick={() => setWeekOffset(w => w - 1)} className="btn-secondary p-2">
            <ChevronLeft className="w-4 h-4" />
          </button>
          <span className="text-sm font-medium min-w-[200px] text-center">
            {weekDays[0].toLocaleDateString('de-DE', { day: 'numeric', month: 'long' })}
            {' – '}
            {weekDays[6].toLocaleDateString('de-DE', { day: 'numeric', month: 'long', year: 'numeric' })}
          </span>
          <button type="button" onClick={() => setWeekOffset(w => w + 1)} className="btn-secondary p-2">
            <ChevronRight className="w-4 h-4" />
          </button>
          {weekOffset !== 0 && (
            <button type="button" className="btn-secondary text-xs px-2" onClick={() => setWeekOffset(0)}>
              Heute
            </button>
          )}
        </div>
      </div>

      <div className="grid grid-cols-7 divide-x divide-slate-800/60 min-h-[300px]">
        {weekDays.map(day => {
          const isToday = day.toDateString() === new Date().toDateString()
          const dayItems = byDay[day.toDateString()] || []
          return (
            <div key={day.toISOString()} className={`p-2 sm:p-3 ${isToday ? 'bg-brand-500/5' : ''}`}>
              <div className={`text-center mb-2 ${isToday ? 'text-brand-400' : 'text-slate-500'}`}>
                <p className="text-[10px] uppercase tracking-wider">
                  {day.toLocaleDateString('de-DE', { weekday: 'short' })}
                </p>
                <p className={`text-lg font-bold ${isToday ? 'text-brand-300' : 'text-slate-300'}`}>
                  {day.getDate()}
                </p>
              </div>
              <div className="space-y-1.5">
                {dayItems.map(item => (
                  <button
                    key={item.id}
                    type="button"
                    className={`campaign-cal-chip w-full text-left ${statusColor(item.status)}`}
                    onClick={() => onOpenCampaign?.(item.id)}
                  >
                    <p className="text-[10px] font-medium text-brand-300">
                      {item.scheduled_start_at
                        ? new Date(item.scheduled_start_at).toLocaleTimeString('de-DE', {
                            hour: '2-digit',
                            minute: '2-digit',
                          })
                        : '—'}
                      {' · '}
                      {statusLabel(item.status)}
                    </p>
                    <p className="text-xs font-medium truncate">{item.name}</p>
                    <p className="text-[10px] text-slate-500 truncate">
                      {item.enrolled > 0 ? `${item.enrolled} Leads` : 'Keine Einschreibungen'}
                      {item.pending_sends > 0 ? ` · ${item.pending_sends} wartend` : ''}
                    </p>
                  </button>
                ))}
              </div>
            </div>
          )
        })}
      </div>

      {items.length === 0 && !loading && (
        <div className="px-6 py-8 text-center text-slate-500 border-t border-slate-800/60">
          <Mail className="w-10 h-10 mx-auto mb-3 opacity-20" />
          <p className="text-sm">Keine geplanten Kampagnen in dieser Woche</p>
          <p className="text-xs mt-1">Nutze den Home-KI-Joystick „Outreach-Kampagne“ oder plane in der Kampagne ein Startdatum.</p>
        </div>
      )}
      {loading && (
        <p className="text-xs text-slate-500 text-center py-3 border-t border-slate-800/60">Lädt Kalender…</p>
      )}
    </div>
  )
}
