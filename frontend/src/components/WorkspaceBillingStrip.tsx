import { useEffect, useState } from 'react'
import { Gift, Loader2, Sparkles } from 'lucide-react'
import { api, type BillingUsage } from '../lib/api'
import BillingManagementButton from './BillingManagementButton'

function pct(used: number, limit: number) {
  if (limit <= 0) return 0
  return Math.min(100, Math.round((used / limit) * 100))
}

export default function WorkspaceBillingStrip() {
  const [usage, setUsage] = useState<BillingUsage | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let cancelled = false
    const returning = new URLSearchParams(window.location.search).get('billing') === 'portal'
    ;(returning ? api.refreshBillingSubscription() : api.getBillingUsage())
      .then(u => {
        if (!cancelled) setUsage(u)
      })
      .catch(() => {
        if (!cancelled) setUsage(null)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  if (loading) {
    return (
      <div className="fancy-card p-4 flex items-center gap-2 text-sm text-slate-500">
        <Loader2 className="w-4 h-4 animate-spin" />
        Kontingent wird geladen…
      </div>
    )
  }

  if (!usage || !usage.billing_active) return null

  const discoverPct = pct(usage.discover_used, usage.discover_limit)
  const mailPct = pct(usage.mails_sent, usage.mails_limit)

  return (
    <div className="fancy-card p-5 space-y-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">Dein Paket</p>
          <p className="text-lg font-bold text-slate-100 mt-1 flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-brand-400" />
            {usage.plan_label}
          </p>
          {usage.period_ends_label && (
            <p className="text-xs text-slate-600 mt-0.5">Monatsperiode bis {usage.period_ends_label}</p>
          )}
        </div>
        <p className="text-sm text-slate-400 tabular-nums shrink-0">
          {usage.price_eur_month} €<span className="text-slate-600">/Mo</span>
        </p>
      </div>

      {usage.can_manage_billing && usage.has_billing_customer && <BillingManagementButton />}

      {(usage.bonus_discover_remaining > 0 || usage.bonus_mails_remaining > 0) && (
        <p className="text-xs text-amber-300/90 flex items-center gap-1.5 -mt-1">
          <Gift className="w-3.5 h-3.5 shrink-0" />
          Bonus: {usage.bonus_discover_remaining} Discover ·{' '}
          {usage.bonus_mails_remaining.toLocaleString('de-DE')} E-Mails übrig
        </p>
      )}

      <div className="space-y-3">
        <div>
          <div className="flex justify-between text-xs mb-1">
            <span className="text-slate-400">Discover (Monat)</span>
            <span className="text-slate-300 tabular-nums">
              {usage.discover_used} / {usage.discover_limit}
              {usage.bonus_discover_remaining > 0 && (
                <span className="text-amber-400/80"> +{usage.bonus_discover_remaining} Bonus</span>
              )}
            </span>
          </div>
          <div className="h-1.5 rounded-full bg-slate-800 overflow-hidden">
            <div
              className="h-full rounded-full bg-gradient-to-r from-brand-700 to-brand-400 transition-all"
              style={{ width: `${discoverPct}%` }}
            />
          </div>
        </div>
        <div>
          <div className="flex justify-between text-xs mb-1">
            <span className="text-slate-400">Outreach-E-Mails</span>
            <span className="text-slate-300 tabular-nums">
              {usage.mails_sent.toLocaleString('de-DE')} / {usage.mails_limit.toLocaleString('de-DE')}
            </span>
          </div>
          <div className="h-1.5 rounded-full bg-slate-800 overflow-hidden">
            <div
              className="h-full rounded-full bg-gradient-to-r from-brand-700 to-brand-400 transition-all"
              style={{ width: `${mailPct}%` }}
            />
          </div>
        </div>
      </div>
    </div>
  )
}
