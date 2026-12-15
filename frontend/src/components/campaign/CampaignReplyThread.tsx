import { useEffect, useMemo, useState } from 'react'
import { ChevronDown, ChevronUp, Mail, EyeOff, Eye } from 'lucide-react'
import type { CampaignLeadReply } from '../../lib/api'

type Props = {
  replies: CampaignLeadReply[]
  leadId: number
  defaultExpanded?: boolean
  className?: string
}

function bodyForDisplay(r: CampaignLeadReply): string {
  if (r.body_text?.trim()) return r.body_text.trim()
  if (r.body_html?.trim()) {
    return r.body_html
      .replace(/<br\s*\/?>/gi, '\n')
      .replace(/<[^>]+>/g, ' ')
      .replace(/\s+/g, ' ')
      .trim()
  }
  return ''
}

export default function CampaignReplyThread({
  replies,
  leadId,
  defaultExpanded = true,
  className = '',
}: Props) {
  const storageKey = `lf-replies-expanded-${leadId}`
  const [expanded, setExpanded] = useState(defaultExpanded)
  const [hiddenIds, setHiddenIds] = useState<Set<number>>(new Set())

  useEffect(() => {
    try {
      const raw = localStorage.getItem(storageKey)
      if (raw === '0') setExpanded(false)
      if (raw === '1') setExpanded(true)
    } catch {
      /* ignore */
    }
  }, [storageKey])

  const toggleExpanded = () => {
    const next = !expanded
    setExpanded(next)
    try {
      localStorage.setItem(storageKey, next ? '1' : '0')
    } catch {
      /* ignore */
    }
  }

  const visible = useMemo(
    () => replies.filter(r => !hiddenIds.has(r.id)),
    [replies, hiddenIds],
  )

  const humanReplies = replies.filter(r => !r.is_auto_reply)
  if (replies.length === 0) return null

  return (
    <section className={`sales-cinema-section ${className}`}>
      <button
        type="button"
        className="w-full flex items-center justify-between gap-2 text-left group"
        onClick={toggleExpanded}
        aria-expanded={expanded}
      >
        <h4 className="sales-section-title mb-0">
          <Mail className="w-4 h-4" />
          Antwort-Verlauf
          <span className="text-[10px] font-normal text-slate-500 ml-2">
            {humanReplies.length} Antwort{humanReplies.length === 1 ? '' : 'en'}
          </span>
        </h4>
        <span className="flex items-center gap-1 text-[10px] text-slate-500 group-hover:text-brand-300">
          {expanded ? (
            <>
              Ausblenden <ChevronUp className="w-4 h-4" />
            </>
          ) : (
            <>
              Anzeigen <ChevronDown className="w-4 h-4" />
            </>
          )}
        </span>
      </button>

      {expanded && (
        <>
          <p className="text-[10px] text-slate-500 mt-2 mb-3 px-1 leading-relaxed">
            Gespeichert für die Historie — auch nach Gewonnen/Archiv. Keine weiteren Kampagnen-Mails
            solange der Lead in <strong className="text-slate-400">Gewartet</strong> ist.
          </p>
          <div className="space-y-3">
            {visible.length === 0 && (
              <p className="text-xs text-slate-600 text-center py-4">Alle Antworten ausgeblendet.</p>
            )}
            {visible.map(r => {
              const body = bodyForDisplay(r)
              return (
                <div
                  key={r.id}
                  className={`rounded-xl border px-3 py-3 ${
                    r.is_auto_reply
                      ? 'border-slate-700/60 bg-slate-900/40'
                      : 'border-amber-500/25 bg-amber-500/[0.06]'
                  }`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-2 mb-1.5">
                    <div className="min-w-0 flex-1">
                      <span className="text-xs font-semibold text-slate-200 block truncate">
                        {r.subject || 'Antwort'}
                        {r.is_auto_reply && (
                          <span className="ml-2 text-[10px] font-normal text-slate-500">
                            Auto-Antwort
                          </span>
                        )}
                      </span>
                      {r.campaign_name && (
                        <span className="text-[10px] text-brand-400/80">{r.campaign_name}</span>
                      )}
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <span className="text-[10px] text-slate-500 tabular-nums">
                        {new Date(r.received_at).toLocaleString('de-DE')}
                      </span>
                      <button
                        type="button"
                        className="p-1 rounded-lg hover:bg-slate-800 text-slate-500 hover:text-slate-300"
                        title="Diese Antwort ausblenden"
                        onClick={() => setHiddenIds(prev => new Set(prev).add(r.id))}
                      >
                        <EyeOff className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                  <p className="text-[10px] text-slate-500 mb-2">{r.from_email}</p>
                  {body ? (
                    <p className="text-sm text-slate-300 leading-relaxed whitespace-pre-wrap">{body}</p>
                  ) : (
                    <p className="text-xs text-slate-600 italic">Kein Textinhalt</p>
                  )}
                </div>
              )
            })}
          </div>
          {hiddenIds.size > 0 && (
            <button
              type="button"
              className="mt-3 text-[10px] text-brand-400 hover:text-brand-300 flex items-center gap-1"
              onClick={() => setHiddenIds(new Set())}
            >
              <Eye className="w-3 h-3" />
              Ausgeblendete wieder anzeigen ({hiddenIds.size})
            </button>
          )}
        </>
      )}
    </section>
  )
}
