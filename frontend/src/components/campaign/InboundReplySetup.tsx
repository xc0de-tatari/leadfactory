import { useEffect, useState } from 'react'
import { Check, Copy, Inbox, ShieldAlert } from 'lucide-react'
import { api } from '../../lib/api'
import { notifySuccess } from '../../lib/notify'
import InboundUnmatchedInbox from './InboundUnmatchedInbox'

type Props = {
  onRefresh?: () => void
  /** Resend-Webhook-Doku — nur für Admins, nicht in Domain Settings */
  showTechnicalSetup?: boolean
}

export default function InboundReplySetup({ onRefresh, showTechnicalSetup = false }: Props) {
  const [info, setInfo] = useState<{
    webhook_url: string
    webhook_secret_configured: boolean
    resend_api_configured: boolean
    unmatched_count: number
    hint: string
  } | null>(null)

  useEffect(() => {
    api.getInboundSetup().then(setInfo).catch(() => setInfo(null))
  }, [])

  const copyUrl = () => {
    if (!info?.webhook_url) return
    void navigator.clipboard.writeText(info.webhook_url)
    notifySuccess('Webhook-URL kopiert')
  }

  if (!info) return null

  const hasUnmatched = (info.unmatched_count ?? 0) > 0
  if (!hasUnmatched && !showTechnicalSetup) return null

  return (
    <>
    {hasUnmatched && (
      <InboundUnmatchedInbox
        onAssigned={() => {
          void api.getInboundSetup().then(setInfo)
          onRefresh?.()
        }}
      />
    )}
    {showTechnicalSetup && (
    <div className="rounded-2xl border border-amber-500/20 bg-amber-500/[0.04] p-4 sm:p-5 mb-6">
      <div className="flex items-start gap-3">
        <div className="w-10 h-10 rounded-xl bg-amber-500/15 flex items-center justify-center shrink-0">
          <Inbox className="w-5 h-5 text-amber-400" />
        </div>
        <div className="min-w-0 flex-1">
            <h3 className="font-semibold text-sm text-slate-100">
              Antworten automatisch (Resend Inbound)
              {(info.unmatched_count ?? 0) > 0 && (
                <span className="ml-2 text-red-400 text-xs font-normal">
                  · {info.unmatched_count} offen
                </span>
              )}
            </h3>
          <p className="text-xs text-slate-500 mt-1 leading-relaxed">{info.hint}</p>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <code className="text-[11px] text-slate-400 bg-slate-950/80 px-2 py-1.5 rounded-lg break-all flex-1 min-w-[200px]">
              {info.webhook_url}
            </code>
            <button type="button" className="btn-secondary text-xs inline-flex items-center gap-1" onClick={copyUrl}>
              <Copy className="w-3.5 h-3.5" />
              Kopieren
            </button>
          </div>
          <ul className="mt-3 text-[11px] text-slate-500 space-y-1 list-disc list-inside">
            <li>Resend Dashboard → Webhooks → Event <strong className="text-slate-400">email.received</strong></li>
            <li>Inbound-Domain in Resend aktivieren (MX)</li>
            <li>
              <code className="text-slate-400">RESEND_WEBHOOK_SECRET</code> in backend/.env (Signing Secret)
            </li>
          </ul>
          <div className="flex flex-wrap gap-3 mt-3">
            {info.resend_api_configured ? (
              <span className="text-[10px] text-emerald-400 flex items-center gap-1">
                <Check className="w-3 h-3" /> RESEND_API_KEY
              </span>
            ) : (
              <span className="text-[10px] text-amber-400 flex items-center gap-1">
                <ShieldAlert className="w-3 h-3" /> RESEND_API_KEY fehlt
              </span>
            )}
            {info.webhook_secret_configured ? (
              <span className="text-[10px] text-emerald-400 flex items-center gap-1">
                <Check className="w-3 h-3" /> Webhook-Secret
              </span>
            ) : (
              <span className="text-[10px] text-amber-400 flex items-center gap-1">
                <ShieldAlert className="w-3 h-3" /> Webhook-Secret empfohlen
              </span>
            )}
          </div>
        </div>
      </div>
    </div>
    )}
    </>
  )
}
