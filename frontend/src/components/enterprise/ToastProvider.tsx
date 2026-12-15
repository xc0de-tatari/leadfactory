import { useEffect, useState } from 'react'
import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react'
import { dismiss, subscribe, type ToastItem } from '../../lib/toast'

const ICONS = {
  success: CheckCircle2,
  error: AlertCircle,
  info: Info,
  warning: AlertCircle,
}

const STYLES = {
  success: 'border-emerald-500/30 bg-emerald-950/90 text-emerald-100',
  error: 'border-red-500/40 bg-red-950/90 text-red-100',
  info: 'border-brand-500/30 bg-slate-900/95 text-slate-200',
  warning: 'border-amber-500/35 bg-amber-950/90 text-amber-100',
}

export default function ToastProvider() {
  const [items, setItems] = useState<ToastItem[]>([])

  useEffect(() => {
    return subscribe(setItems)
  }, [])

  if (items.length === 0) return null

  return (
    <div
      className="fixed top-4 right-4 z-[200] flex flex-col gap-2 max-w-sm w-full pointer-events-none"
      aria-live="polite"
    >
      {items.map(t => {
        const Icon = ICONS[t.type]
        return (
          <div
            key={t.id}
            className={`pointer-events-auto fancy-card px-4 py-3 flex gap-3 items-start shadow-xl ${STYLES[t.type]}`}
          >
            <Icon className="w-4 h-4 shrink-0 mt-0.5 opacity-90" />
            <div className="min-w-0 flex-1">
              <p className="text-sm leading-snug">{t.message}</p>
              {t.requestId && (
                <p className="text-[10px] opacity-60 mt-1 font-mono">Support-ID: {t.requestId}</p>
              )}
            </div>
            <button
              type="button"
              onClick={() => dismiss(t.id)}
              className="shrink-0 opacity-60 hover:opacity-100"
              aria-label="Schließen"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        )
      })}
    </div>
  )
}
