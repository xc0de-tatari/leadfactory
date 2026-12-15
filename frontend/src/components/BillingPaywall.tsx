import { useCallback, useEffect, useState } from 'react'
import { ArrowRight, Check, Gift, Loader2, Lock, Sparkles } from 'lucide-react'
import Logo from './Logo'
import LegalFooterLinks from './LegalFooterLinks'
import BillingManagementButton from './BillingManagementButton'
import { COMPANY } from '../legal/company'
import { api, type BillingPlanPublic, type BillingUsage, type SubscriptionTerms } from '../lib/api'
import { notifyApiError, notifySuccess } from '../lib/notify'
import { getActiveTenantSlug } from '../lib/auth'

const VALID_PLANS = ['starter', 'growth', 'agency'] as const
const billingSessionKey = () => `lf_billing_session_id:${getActiveTenantSlug() || 'default'}`

type Props = {
  onActivated: () => void
  initialPlanSlug?: string | null
}

function planLabel(slug: string) {
  const labels: Record<string, string> = { starter: 'Starter', growth: 'Growth', agency: 'Agency' }
  return labels[slug] ?? slug
}

async function confirmBillingAfterPayment(sessionId: string | null): Promise<boolean> {
  try {
    if (sessionId) {
      const synced = await api.syncBillingCheckout(sessionId)
      if (synced.billing_active) return true
    }
    const usage = await api.getBillingUsage()
    return usage.billing_active
  } catch {
    try {
      const usage = await api.getBillingUsage()
      return usage.billing_active
    } catch {
      return false
    }
  }
}

export default function BillingPaywall({ onActivated, initialPlanSlug }: Props) {
  const [terms, setTerms] = useState<SubscriptionTerms | null>(null)
  const [termsAccepted, setTermsAccepted] = useState(false)
  const [earlyServiceRequested, setEarlyServiceRequested] = useState(false)
  const [usage, setUsage] = useState<BillingUsage | null>(null)
  const [plansError, setPlansError] = useState(false)
  const [plans, setPlans] = useState<BillingPlanPublic[]>([])
  const [stripeOk, setStripeOk] = useState<boolean | null>(null)
  const [loading, setLoading] = useState<string | null>(null)
  const [checkoutError, setCheckoutError] = useState<string | null>(null)
  const [activating, setActivating] = useState(false)
  const [cancelledCheckout, setCancelledCheckout] = useState(false)

  const planFromUrl = (() => {
    const p = new URLSearchParams(window.location.search).get('plan')
    return p && VALID_PLANS.includes(p as (typeof VALID_PLANS)[number]) ? p : null
  })()

  const checkoutPlan = initialPlanSlug && VALID_PLANS.some(p => p === initialPlanSlug) ? initialPlanSlug : planFromUrl

  useEffect(() => {
    void api.getBillingPlans().then(r => setPlans(r.plans)).catch(() => setPlansError(true))
    void api.getSubscriptionTerms().then(setTerms).catch(() => setCheckoutError('Vertragsinformationen konnten nicht geladen werden. Bitte Seite neu laden.'))
    const returning = new URLSearchParams(window.location.search).get('billing') === 'portal'
    void (returning ? api.refreshBillingSubscription() : api.getBillingUsage()).then(u => {
      setUsage(u)
      if (u.billing_active) onActivated()
    }).catch(() => setCheckoutError('Abostatus konnte nicht geladen werden. Bitte Seite neu laden.'))
    void api
      .getStripeConfigured()
      .then(r => setStripeOk(r.configured))
      .catch(() => setStripeOk(false))
  }, [])

  const activatePlan = useCallback(
    async (slug: string) => {
      if (!terms?.checkout_available || !termsAccepted || !earlyServiceRequested) {
        setCheckoutError('Bitte lesen und bestätigen Sie die Abonnementbedingungen und den gewünschten Leistungsbeginn.')
        return
      }
      setLoading(slug)
      setCheckoutError(null)
      setCancelledCheckout(false)
      try {
        const { checkout_url } = await api.createBillingCheckout(slug, {
          terms_version: terms.version, terms_accepted: termsAccepted, early_service_requested: earlyServiceRequested,
        })
        window.location.href = checkout_url
      } catch (e) {
        const msg = e instanceof Error ? e.message : ''
        notifyApiError(e, 'Checkout')
        setCheckoutError(msg || 'Checkout fehlgeschlagen. Bitte erneut versuchen.')
      } finally {
        setLoading(null)
      }
    },
    [terms, termsAccepted, earlyServiceRequested],
  )

  useEffect(() => {
    const params = new URLSearchParams(window.location.search)

    if (params.get('billing') === 'cancel') {
      setCancelledCheckout(true)
      window.history.replaceState({}, '', '/app')
      return
    }

    const isSuccess = params.get('billing') === 'success'
    const sessionFromUrl = params.get('session_id')
    const storedSession = sessionStorage.getItem(billingSessionKey())
    const sessionId = sessionFromUrl || storedSession

    if (sessionFromUrl) {
      sessionStorage.setItem(billingSessionKey(), sessionFromUrl)
    }

    if (!isSuccess && !storedSession) return

    setActivating(true)
    setCheckoutError(null)
    window.history.replaceState({}, '', '/app')

    let cancelled = false

    void (async () => {
      for (let attempt = 0; attempt < 20 && !cancelled; attempt += 1) {
        if (await confirmBillingAfterPayment(sessionId)) {
          sessionStorage.removeItem(billingSessionKey())
          notifySuccess('Zahlung bestätigt — willkommen in LeadFactory!')
          onActivated()
          return
        }
        if (attempt < 19) {
          await new Promise(r => window.setTimeout(r, 2000))
        }
      }
      if (!cancelled) {
        setActivating(false)
        setCheckoutError(
          'Zahlung wird noch verarbeitet. Bitte in 1–2 Minuten die Seite neu laden — ' +
            'dein Konto wird dann freigeschaltet.',
        )
      }
    })()

    return () => {
      cancelled = true
    }
  }, [onActivated])

  const highlighted = checkoutPlan ? plans.find(p => p.slug === checkoutPlan) : null

  if (activating) {
    return (
      <div className="min-h-screen bg-slate-950 flex flex-col items-center justify-center gap-4 px-6">
        <Logo showTagline size="sm" />
        <Loader2 className="w-10 h-10 animate-spin text-brand-400" />
        <p className="text-slate-300 text-center max-w-md">
          Zahlungsstatus wird geprüft…
        </p>
        <p className="text-xs text-slate-600 text-center max-w-sm">
          Das dauert meist nur wenige Sekunden.
        </p>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-slate-950 flex flex-col">
      <header className="border-b border-slate-800/80 px-6 py-5 flex items-center justify-between">
        <Logo showTagline size="sm" />
        <p className="text-xs text-slate-500 hidden sm:flex items-center gap-1.5">
          <Lock className="w-3.5 h-3.5" />
          Sichere Zahlung via Stripe
        </p>
      </header>

      <main className="flex-1 flex flex-col items-center justify-center px-4 py-12">
        <div className="max-w-3xl w-full text-center mb-10">
          <p className="lp-kicker justify-center mb-3">
            <Sparkles className="w-4 h-4" />
            LeadFactory · Freischaltung
          </p>
          <h1 className="text-3xl sm:text-4xl font-bold text-white tracking-tight leading-tight">
            {checkoutPlan
              ? `Plan ${planLabel(checkoutPlan)} sichern`
              : 'Ein Schritt bis zu deinem ersten Discover-Lauf.'}
          </h1>
          <p className="text-slate-400 mt-4 text-sm sm:text-base max-w-xl mx-auto leading-relaxed">
            Monatliches Abonnement. Nach bestätigter Zahlung wird dein Workspace freigeschaltet.
          </p>
        </div>

        {terms && <section className="max-w-3xl w-full mb-8 space-y-4 text-sm text-slate-300" aria-label="Abonnementbedingungen">
          {!terms.checkout_available && <p role="alert" className="text-amber-200">Neue Abonnements sind derzeit noch nicht buchbar. Bestehende Abos können weiterhin verwaltet werden.</p>}
          <p>Monatliche Zahlung im Voraus. Automatische Verlängerung bis zur Kündigung zum Ende des bezahlten Abrechnungszeitraums. Der einmalige Datenbankkauf ist nicht enthalten.</p>
          <details className="fancy-card p-4"><summary className="cursor-pointer font-semibold">Abonnementbedingungen und Widerrufsbelehrung lesen</summary>
            <pre className="whitespace-pre-wrap font-sans mt-4 text-xs leading-relaxed max-h-80 overflow-auto">{terms.text}</pre>
          </details>
          <label className="flex items-start gap-3"><input type="checkbox" className="mt-1" checked={termsAccepted} onChange={e => setTermsAccepted(e.target.checked)} />
            <span>{terms.declarations.terms_accepted}</span></label>
          <label className="flex items-start gap-3"><input type="checkbox" className="mt-1" checked={earlyServiceRequested} onChange={e => setEarlyServiceRequested(e.target.checked)} />
            <span>{terms.declarations.early_service_requested}</span></label>
          <p className="text-xs text-slate-400">Die Vertragsbestätigung erhalten Sie an die im Zahlungsabschluss angegebene E-Mail-Adresse. Bitte prüfen Sie diese vor dem Abschluss.</p>
          {terms.cancellation_url && <a href={terms.cancellation_url} className="underline">Verträge hier kündigen</a>}
        </section>}

        {plansError && <p role="alert" className="text-red-300 mb-6">Preise konnten nicht geladen werden. Bitte Seite neu laden.</p>}
        {usage && !usage.can_manage_billing && <p className="text-amber-200 mb-6">Bitte wenden Sie sich zur Freischaltung an den Workspace-Inhaber oder Administrator.</p>}
        {usage?.has_billing_customer && usage.can_manage_billing && <div className="mb-8"><BillingManagementButton /></div>}
        {cancelledCheckout && (
          <p className="text-sm text-amber-200/90 mb-6 max-w-md text-center leading-relaxed">
            Checkout verlassen — du kannst denselben Plan erneut öffnen. Ein anderer Plan ist nach Ablauf des offenen Checkouts auswählbar.
          </p>
        )}

        {checkoutPlan && highlighted && (
          <div className="fancy-card p-8 max-w-md w-full text-center mb-8 border-brand-500/30">
            <p className="text-2xl font-bold text-white">{highlighted.label}</p>
            <p className="text-3xl font-extrabold text-white mt-2 tabular-nums">
              {highlighted.price_eur_month}
              <span className="text-sm font-normal text-slate-500 ml-1">€ / Monat inkl. MwSt.</span>
            </p>
            <p className="text-sm text-slate-300 mt-4">
              {highlighted.discover_per_month} Discover und {highlighted.mails_per_month.toLocaleString('de-DE')} E-Mails pro Monat · bis zu {highlighted.max_users} Nutzer.
            </p>
            <p className="text-xs text-slate-400 mt-2">Monatliche Zahlung; Kündigung zum Ende des bezahlten Zeitraums. Separater Datenbankkauf nicht enthalten.</p>
            <button
              type="button"
              disabled={loading !== null || stripeOk !== true || !usage?.can_manage_billing || !terms?.checkout_available || !termsAccepted || !earlyServiceRequested}
              className="btn-primary w-full mt-6 flex items-center justify-center gap-2 font-medium"
              onClick={() => void activatePlan(checkoutPlan)}
            >
              {loading === checkoutPlan ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <>
                  Weiter zum zahlungspflichtigen Abo
                  <ArrowRight className="w-4 h-4" />
                </>
              )}
            </button>
            {checkoutError && (
              <p className="text-sm text-red-300 mt-4 leading-relaxed">{checkoutError}</p>
            )}
          </div>
        )}

        {!checkoutPlan && (
          <div className="grid md:grid-cols-3 gap-4 w-full max-w-5xl">
            {plans.map(plan => (
              <article
                key={plan.slug}
                className={`fancy-card p-6 flex flex-col text-left ${
                  plan.featured ? 'border-brand-500/40 ring-1 ring-brand-500/20' : ''
                }`}
              >
                {plan.badge && (
                  <span className="text-[10px] font-bold uppercase tracking-wider text-brand-300 mb-2">
                    {plan.badge === 'Beliebt' ? 'Empfohlen' : plan.badge}
                  </span>
                )}
                <h2 className="text-xl font-bold text-white">{plan.label}</h2>
                <p className="text-3xl font-extrabold text-white mt-2 tabular-nums">
                  {plan.price_eur_month}
                  <span className="text-sm font-normal text-slate-500 ml-1">€ / Monat inkl. MwSt.</span>
                </p>
                <p className="text-xs text-amber-300/90 mt-3 flex items-start gap-1.5 leading-snug">
                  <Gift className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                  Start-Bonus: +{plan.welcome_bonus_discover} Discover · +{plan.welcome_bonus_mails.toLocaleString('de-DE')} E-Mails
                </p>
                <ul className="mt-4 space-y-2 text-sm text-slate-300 flex-1">
                  <li className="flex gap-2">
                    <Check className="w-4 h-4 text-brand-400 shrink-0" />
                    {plan.discover_per_month} Discover / Monat
                  </li>
                  <li className="flex gap-2">
                    <Check className="w-4 h-4 text-brand-400 shrink-0" />
                    {plan.mails_per_month.toLocaleString('de-DE')} E-Mails / Monat
                  </li>
                  <li className="flex gap-2">
                    <Check className="w-4 h-4 text-brand-400 shrink-0" />
                    Bis zu {plan.max_users} Nutzer
                  </li>
                </ul>
                <button
                  type="button"
                  disabled={loading !== null || stripeOk !== true || !usage?.can_manage_billing || !terms?.checkout_available || !termsAccepted || !earlyServiceRequested}
                  className={`mt-5 w-full ${plan.featured ? 'btn-primary' : 'btn-secondary'} flex items-center justify-center gap-2 font-medium`}
                  onClick={() => void activatePlan(plan.slug)}
                >
                  {loading === plan.slug ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <>
                      {plan.slug === 'growth' ? 'Growth sichern' : `${plan.label} sichern`}
                      <ArrowRight className="w-4 h-4" />
                    </>
                  )}
                </button>
              </article>
            ))}
          </div>
        )}

        {checkoutPlan && !highlighted && stripeOk !== null && (
          <p className="text-sm text-slate-400">Pläne werden geladen…</p>
        )}

        {checkoutError && !checkoutPlan && (
          <p className="text-sm text-red-300 mt-4 max-w-md text-center leading-relaxed">{checkoutError}</p>
        )}

        <p className="text-xs text-slate-600 mt-10 max-w-md text-center leading-relaxed">
          Kein Testzugang. Volle Kapazität ab der ersten Zahlung.
        </p>

        {stripeOk === false && (
          <p role="alert" className="text-sm text-amber-200 mt-3">Online-Zahlung derzeit nicht verfügbar. Bitte versuchen Sie es später erneut.</p>
        )}

        <LegalFooterLinks className="mt-8" />
        <p className="text-[10px] text-slate-700 mt-2 text-center max-w-md">
          Automatische monatliche Verlängerung bis zur Kündigung. Abrechnung durch {COMPANY.legalName}. Bitte lesen Sie vor dem Abschluss die Vertragsbedingungen.
        </p>
      </main>
    </div>
  )
}
