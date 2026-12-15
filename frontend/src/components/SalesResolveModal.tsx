import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { Building2, Check, Loader2, Sparkles, X } from 'lucide-react'
import { api } from '../lib/api'
import {
  feedbackOptionsForTarget,
  itemTypeForResolve,
  SalesResolveTarget,
} from '../lib/salesResolve'

type Props = {
  target: SalesResolveTarget
  onClose: () => void
  onResolved: () => void
}

export default function SalesResolveModal({ target, onClose, onResolved }: Props) {
  const options = feedbackOptionsForTarget(target)
  const [feedback, setFeedback] = useState(options[0]?.id ?? 'completed')
  const [comment, setComment] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    setFeedback(options[0]?.id ?? 'completed')
    setComment('')
    setError('')
  }, [target.title, target.entityId, target.notificationId, options])

  const resolve = async () => {
    setBusy(true)
    setError('')
    try {
      const me = await api.getSalesMe()
      const payload = {
        feedback,
        comment: comment.trim() || undefined,
        author_name: me.display_name,
      }

      if (target.notificationId) {
        await api.resolveNotification(target.notificationId, payload)
      } else {
        const itemType = itemTypeForResolve(target)
        const itemId = target.entityId
        if (!itemType || !itemId) {
          throw new Error('Diese Aktivität kann nicht abgeschlossen werden.')
        }
        await api.resolveSalesItem({
          lead_id: target.leadId,
          item_type: itemType,
          item_id: itemId,
          ...payload,
        })
      }
      onResolved()
      onClose()
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Speichern fehlgeschlagen')
    } finally {
      setBusy(false)
    }
  }

  return createPortal(
    <div
      className="fixed inset-0 z-[200] flex items-center justify-center p-4 bg-black/75 backdrop-blur-md"
      role="dialog"
      aria-modal="true"
      onClick={onClose}
    >
      <div className="fancy-modal w-full max-w-md fancy-fade-in shadow-2xl" onClick={e => e.stopPropagation()}>
        <div className="flex items-start justify-between mb-4">
          <div>
            <div className="keynote-kicker mb-1">
              <Sparkles className="w-3.5 h-3.5" />
              Erledigen
            </div>
            <h3 className="text-lg font-bold text-white pr-4">{target.title}</h3>
            {target.body && <p className="text-sm text-slate-500 mt-1">{target.body}</p>}
            {target.leadName && (
              <p className="text-xs text-brand-400 mt-2 flex items-center gap-1">
                <Building2 className="w-3.5 h-3.5" />
                {target.leadName}
              </p>
            )}
          </div>
          <button type="button" onClick={onClose} className="p-2 rounded-xl hover:bg-slate-800/80 text-slate-500">
            <X className="w-5 h-5" />
          </button>
        </div>

        <p className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold mb-2">Feedback</p>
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

        <button
          type="button"
          className="btn-primary w-full mt-5 text-sm flex items-center justify-center gap-2"
          disabled={busy}
          onClick={resolve}
        >
          {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Check className="w-4 h-4" />}
          Als erledigt markieren
        </button>
      </div>
    </div>,
    document.body,
  )
}
