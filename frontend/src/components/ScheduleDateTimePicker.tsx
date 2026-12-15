import { useMemo } from 'react'
import { Calendar, Clock } from 'lucide-react'

type Props = {
  value: string
  onChange: (isoLocal: string) => void
  minMinutesFromNow?: number
  className?: string
}

/** datetime-local Wert: YYYY-MM-DDTHH:mm (Browser-Lokalzeit = Europe/Berlin für DE-Nutzer). */

function defaultMinLocal(): string {
  const d = new Date(Date.now() + 5 * 60 * 1000)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

function splitLocal(isoLocal: string): { date: string; time: string } {
  if (!isoLocal || !isoLocal.includes('T')) {
    const m = defaultMinLocal()
    const [date, time] = m.split('T')
    return { date, time: time || '09:00' }
  }
  const [date, time] = isoLocal.split('T')
  return { date, time: (time || '09:00').slice(0, 5) }
}

function joinLocal(date: string, time: string): string {
  if (!date) return ''
  return `${date}T${time || '09:00'}`
}

export function formatSchedulePreview(isoLocal: string): string {
  if (!isoLocal) return ''
  const d = new Date(isoLocal)
  if (Number.isNaN(d.getTime())) return isoLocal
  return d.toLocaleString('de-DE', {
    weekday: 'short',
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export default function ScheduleDateTimePicker({
  value,
  onChange,
  minMinutesFromNow = 5,
  className = '',
}: Props) {
  const minLocal = useMemo(() => {
    const d = new Date(Date.now() + minMinutesFromNow * 60 * 1000)
    const pad = (n: number) => String(n).padStart(2, '0')
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
  }, [minMinutesFromNow])

  const { date, time } = splitLocal(value || minLocal)

  return (
    <div className={`space-y-3 ${className}`}>
      <div className="grid sm:grid-cols-2 gap-3">
        <div>
          <label className="text-xs text-slate-400 flex items-center gap-1.5 mb-1">
            <Calendar className="w-3.5 h-3.5" />
            Datum
          </label>
          <input
            type="date"
            className="input text-sm w-full"
            min={minLocal.slice(0, 10)}
            value={date}
            onChange={e => onChange(joinLocal(e.target.value, time))}
          />
        </div>
        <div>
          <label className="text-xs text-slate-400 flex items-center gap-1.5 mb-1">
            <Clock className="w-3.5 h-3.5" />
            Uhrzeit
          </label>
          <input
            type="time"
            className="input text-sm w-full"
            value={time}
            onChange={e => onChange(joinLocal(date, e.target.value))}
          />
        </div>
      </div>
      {value && (
        <p className="text-[11px] text-brand-300/90">
          Geplant: {formatSchedulePreview(value)} (automatischer Start)
        </p>
      )}
    </div>
  )
}

export function initialScheduleLocal(hoursAhead = 24): string {
  const d = new Date(Date.now() + hoursAhead * 60 * 60 * 1000)
  d.setMinutes(0, 0, 0)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:00`
}
