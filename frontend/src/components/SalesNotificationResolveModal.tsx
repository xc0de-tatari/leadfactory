import { useEffect, useState } from 'react'
import { Building2, Check, Loader2, Sparkles, X } from 'lucide-react'
import { api, SalesNotification } from '../lib/api'
import { feedbackOptionsForNotification } from '../lib/notificationFeedback'

type Props = {
  notification: SalesNotification
  onClose: () => void
  onResolved: () => void
  onOpenLead?: (leadId: number) => void
}

export default function SalesNotificationResolveModal({
  notification,
  onClose,
  onResolved,
  onOpenLead,
}: Props) {
  const options = feedbackOptionsForNotification(notification)
  const [feedback, setFeedback] = useState(options[0]?.id ?? 'completed')
  const [comment, setComment] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    setFeedback(options[0]?.id ?? 'completed')
    setComment('')
    setError('')
  }, [notification.id, options])

  const resolve = async () => {
    setBusy(true)
    setError('')
    try {
      const me = await api.getSalesMe()
      await api.resolveNotification(notification.id, {
        feedback,
        comment: comment.trim() || undefined,
        author_name: me.display_name,
      })
      onResolved()
      onClose()
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Speichern fehlgeschlagen')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div
      className="fixed inset-0 z-[110] flex items-center justify-center p-4 bg-black/70 backdrop-blur-md"
      onClick={onClose}
    >
      <div className="fancy-modal w-full max-w-md fancy-fade-in" onClick={e => e.stopPropagation()}>
        <div className="flex items-start justify-between mb-4">
          <div>
            <div className="keynote-kicker mb-1">
              <Sparkles className="w-3.5 h-3.5" />
              Erledigen
            </div>
            <h3 className="text-lg font-bold text-white pr-4">{notification.title}</h3>
            {notification.body && (
              <p className="text-sm text-slate-500 mt-1">{notification.body}</p>
            )}
            {notification.lead_company_name && (
              <p className="text-xs text-brand-400 mt-2 flex items-center gap-1">
                <Building2 className="w-3.5 h-3.5" />
                {notification.lead_company_name}
              </p>
            )}
          </div>
          <button type="button" onClick={onClose} className="p-2 rounded-xl hover:bg-slate-800/80 text-slate-500">
            <X className="w-5 h-5" />
          </button>
        </div>

        <p className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold mb-2">
          Feedback
        </p>
        <div className="flex flex-wrap gap-2 mb-4">
          {options.map(opt => (
            <button
              key={opt.id}
              type="button"
              onClick={() => setFeedback(opt.id)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-all ${
                feedback === opt.id
                  ? 'border-brand-500/50 bg-brand-500/15 text-brand-200'
                  : 'border-slate-700 text-slate-400 hover:border-slate-600'
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>

        <label className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">
          Kommentar (optional)
        </label>
        <textarea
          className="sales-comment-input mt-2 min-h-[88px]"
          placeholder="Kurze Notiz zum Abschluss…"
          value={comment}
          onChange={e => setComment(e.target.value)}
        />

        {error && <p className="text-xs text-red-400 mt-2">{error}</p>}

        <div className="flex flex-col sm:flex-row gap-2 mt-5">
          {notification.lead_id && onOpenLead && (
            <button
              type="button"
              className="btn-secondary text-sm flex-1"
              onClick={() => {
                onOpenLead(notification.lead_id!)
                onClose()
              }}
            >
              Lead öffnen
            </button>
          )}
          <button
            type="button"
            className="btn-primary text-sm flex-1 flex items-center justify-center gap-2"
            disabled={busy}
            onClick={resolve}
          >
            {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Check className="w-4 h-4" />}
            Als erledigt markieren
          </button>
        </div>
      </div>
    </div>
  )
}
