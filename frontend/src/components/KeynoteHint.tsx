import { useCallback, useEffect, useState, type ComponentType, type ReactNode } from 'react'
import {
  AlertCircle, CheckCircle2, Clock, Info, Sparkles, X,
} from 'lucide-react'

export type KeynoteHintVariant = 'info' | 'warning' | 'success' | 'error' | 'loading'

const VARIANT_STYLES: Record<KeynoteHintVariant, string> = {
  info: 'border-brand-500/25 bg-gradient-to-br from-brand-500/12 via-slate-950/70 to-slate-950/90 text-slate-200',
  warning: 'border-amber-400/25 bg-gradient-to-br from-amber-500/14 via-slate-950/75 to-slate-950/90 text-amber-50/95',
  success: 'border-emerald-500/25 bg-gradient-to-br from-emerald-500/12 via-slate-950/70 to-slate-950/90 text-emerald-100',
  error: 'border-red-500/30 bg-gradient-to-br from-red-500/12 via-slate-950/75 to-slate-950/90 text-red-100',
  loading: 'border-amber-400/20 bg-gradient-to-br from-amber-500/10 via-slate-950/80 to-slate-950/90 text-amber-100/90',
}

const DEFAULT_ICONS: Record<KeynoteHintVariant, ComponentType<{ className?: string }>> = {
  info: Info,
  warning: Sparkles,
  success: CheckCircle2,
  error: AlertCircle,
  loading: Clock,
}

const ICON_COLORS: Record<KeynoteHintVariant, string> = {
  info: 'text-brand-400',
  warning: 'text-amber-400',
  success: 'text-emerald-400',
  error: 'text-red-400',
  loading: 'text-amber-400 animate-pulse',
}

type Props = {
  id?: string
  children: ReactNode
  variant?: KeynoteHintVariant
  title?: string
  dismissible?: boolean
  onDismiss?: () => void
  /** Persistiert Schließen im Browser (statische Hinweise) */
  storageKey?: string
  className?: string
  icon?: ComponentType<{ className?: string }>
}

export function statusHintVariant(message: string): KeynoteHintVariant {
  if (message.startsWith('Fehler')) return 'error'
  if (message.includes('…')) return 'loading'
  if (
    message.startsWith('Gestoppt')
    || /gespeichert|hinzugefügt|gesendet|angelegt|übernommen|Test-Mail/i.test(message)
  ) {
    return 'success'
  }
  if (message.startsWith('Hinweis') || message.includes('wartend') || message.includes('Mindestens')) {
    return 'warning'
  }
  return 'info'
}

export default function KeynoteHint({
  id,
  children,
  variant = 'info',
  title,
  dismissible = true,
  onDismiss,
  storageKey,
  className = '',
  icon,
}: Props) {
  const [dismissed, setDismissed] = useState(false)

  useEffect(() => {
    if (!storageKey) return
    try {
      setDismissed(localStorage.getItem(`lf-hint:${storageKey}`) === '1')
    } catch {
      /* ignore */
    }
  }, [storageKey])

  const dismiss = useCallback(() => {
    if (storageKey) {
      try {
        localStorage.setItem(`lf-hint:${storageKey}`, '1')
      } catch {
        /* ignore */
      }
    }
    setDismissed(true)
    onDismiss?.()
  }, [storageKey, onDismiss])

  if (dismissed) return null

  const Icon = icon ?? DEFAULT_ICONS[variant]

  return (
    <div
      id={id}
      role="status"
      className={`keynote-hint relative rounded-2xl border backdrop-blur-xl shadow-lg shadow-black/20 ${VARIANT_STYLES[variant]} ${className}`}
    >
      <div className="flex items-start gap-3 px-4 py-3.5 pr-12">
        <div className="w-9 h-9 rounded-xl border border-white/10 bg-black/20 flex items-center justify-center shrink-0">
          <Icon className={`w-4 h-4 ${ICON_COLORS[variant]}`} />
        </div>
        <div className="min-w-0 flex-1 pt-0.5">
          {title && (
            <p className="text-[10px] uppercase tracking-widest font-semibold opacity-70 mb-1">
              {title}
            </p>
          )}
          <div className="text-sm leading-relaxed">{children}</div>
        </div>
      </div>
      {dismissible && (
        <button
          type="button"
          onClick={dismiss}
          aria-label="Hinweis schließen"
          className="absolute top-3 right-3 w-7 h-7 rounded-full border border-white/10 bg-black/25 backdrop-blur-sm
            flex items-center justify-center text-slate-400 hover:text-white hover:bg-white/10 hover:border-white/20
            transition-all duration-200"
        >
          <X className="w-3.5 h-3.5" strokeWidth={2} />
        </button>
      )}
    </div>
  )
}
