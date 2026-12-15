import { useCallback, useEffect, useState } from 'react'
import { ArrowRight, Check, Download, Loader2 } from 'lucide-react'
import Logo from '../components/Logo'
import PurchaseWorkspaceImport from '../components/PurchaseWorkspaceImport'
import { shopApi, type ShopOrderStatus } from '../lib/shopApi'
import { companyFooterLine } from '../legal/company'

function getToken(): string | null {
  const params = new URLSearchParams(window.location.search)
  return params.get('t')
}

export default function DatabaseShopSuccessPage() {
  const token = getToken()
  const [order, setOrder] = useState<ShopOrderStatus | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [pollingEnded, setPollingEnded] = useState(false)
  const [format, setFormat] = useState<'csv' | 'xlsx' | 'json'>('csv')

  const poll = useCallback(async () => {
    if (!token) {
      setError('Der Bestelllink ist unvollständig. Bitte öffne den vollständigen Link aus deiner Bestätigung.')
      setLoading(false)
      return
    }
    try {
      const status = await shopApi.orderStatus(token)
      setOrder(status)
      setError(null)
      if (!status.download_ready && !['failed', 'ready'].includes(status.status)) {
        return false
      }
      return true
    } catch {
      setError('Bestellung konnte nicht geladen werden.')
      return true
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => {
    document.documentElement.classList.add('lp-page')
    return () => document.documentElement.classList.remove('lp-page')
  }, [])

  useEffect(() => {
    let cancelled = false
    let attempts = 0
    let timer: number | undefined

    const run = async () => {
      const done = await poll()
      if (cancelled || done) return
      attempts += 1
      if (attempts < 20) {
        timer = window.setTimeout(run, 2000)
      } else {
        setPollingEnded(true)
      }
    }

    void run()
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [poll])

  const downloadHref = token ? shopApi.downloadUrl(token, format) : '#'
  const ready = order?.download_ready
  const expired = order?.status === 'ready' && !ready && !!order.download_expires_at && new Date(order.download_expires_at).getTime() <= Date.now()

  return (
    <div className="lp-root min-h-screen flex flex-col">
      <header className="lp-nav border-b border-slate-800/60">
        <div className="lp-container lp-nav-inner py-4">
          <a href="/" className="lp-nav-logo">
            <Logo showTagline={false} size="sm" />
          </a>
        </div>
      </header>

      <main className="flex-1 lp-container py-16 sm:py-24">
        {import.meta.env.DEV && import.meta.env.VITE_CATALOG_DEMO === 'true' && <p className="text-center text-sm text-amber-200 mb-6">Synthetische Testbestellung · keine echte Zahlung</p>}
        <div className="max-w-lg mx-auto text-center lp-shop-success fancy-card p-8 sm:p-10">
          {loading && !order ? (
            <div className="py-8">
              <Loader2 className="w-10 h-10 animate-spin text-brand-400 mx-auto mb-4" />
              <p className="text-slate-400">Zahlung wird bestätigt…</p>
            </div>
          ) : error ? (
            <>
              <p className="text-red-400 mb-4">{error}</p>
              {token && <button type="button" className="btn-primary mb-4" onClick={() => void poll()}>Erneut versuchen</button>}
              <a href="/datenbanken" className="btn-secondary inline-flex items-center gap-2">
                Zurück zum Shop
              </a>
            </>
          ) : order?.status === 'failed' ? (
            <>
              <h1 className="lp-h2 text-xl mb-3">Etwas ist schiefgelaufen</h1>
              <p className="lp-body mb-6">{order.error_message ?? 'Die Bereitstellung konnte nicht abgeschlossen werden.'}</p>
              <p className="text-sm text-slate-400">Bestellung {order.order_number} — bitte kontaktiere uns mit dieser Bestellnummer. Bestelle nicht erneut.</p>
              <a href="/impressum" className="btn-secondary mt-4 inline-flex">Kontakt & Support</a>
            </>
          ) : expired ? (
            <>
              <h1 className="lp-h2 text-xl mb-3">Download-Link abgelaufen</h1>
              <p className="lp-body">Die Download-Frist für Bestellung {order?.order_number} ist abgelaufen. Bitte wende dich mit dieser Bestellnummer an unseren Support.</p>
              <a href="/impressum" className="btn-secondary mt-6 inline-flex">Kontakt & Support</a>
            </>
          ) : ready ? (
            <>
              <div className="w-14 h-14 rounded-2xl bg-brand-500/15 border border-brand-500/30 flex items-center justify-center mx-auto mb-6">
                <Check className="w-7 h-7 text-brand-400" />
              </div>
              <h1 className="lp-h2 text-2xl sm:text-3xl mb-2">Deine Datenbank ist bereit</h1>
              <p className="lp-body mb-2">
                Bestellung <strong className="text-white">{order?.order_number}</strong>
              </p>
              <p className="text-sm text-slate-500 mb-8">
                {order?.quantity_deliverable.toLocaleString('de-DE')} Leads · {order?.quality_label} ·{' '}
                {order?.price_eur.toLocaleString('de-DE', { style: 'currency', currency: 'EUR' })}
              </p>
              <label className="block text-sm text-slate-400 mb-2" htmlFor="export-format">Dateiformat</label>
              <select id="export-format" value={format} onChange={e => setFormat(e.target.value as typeof format)} className="lp-shop-input w-full mb-4"><option value="csv">CSV · Excel & CRM</option><option value="xlsx">Excel-Arbeitsmappe (.xlsx)</option><option value="json">JSON · Datenintegration</option></select>
              <a
                href={downloadHref}
                className="btn-primary inline-flex items-center gap-2 text-base px-8 py-3 w-full sm:w-auto justify-center"
              >
                <Download className="w-5 h-5" />
                {format.toUpperCase()} herunterladen
              </a>
              <p className="text-xs text-slate-600 mt-6">
                Bewahre diesen Bestelllink sicher auf. {order?.download_expires_at ? `Download bis ${new Date(order.download_expires_at).toLocaleDateString('de-DE')}.` : ''}
              </p>
              {order?.confirmation_status !== 'accepted' && <p className="text-xs text-amber-200 mt-4">Die E-Mail-Bestätigung ist noch nicht als versendet bestätigt. Bewahre diesen Bestelllink auf; bei Rückfragen hilft dir unser <a href="/impressum" className="underline">Support</a>.</p>}
              {token && <PurchaseWorkspaceImport token={token} />}
            </>
          ) : (
            <>
              {!pollingEnded && <Loader2 className="w-10 h-10 animate-spin text-brand-400 mx-auto mb-4" />}
              <h1 className="lp-h2 text-xl mb-2">{pollingEnded ? 'Bestätigung steht noch aus' : 'Bestellung wird geprüft'}</h1>
              <p className="lp-body">
                Bestellung {order?.order_number} — {order?.status === 'pending_payment' ? 'Die Zahlungsbestätigung liegt noch nicht vor.' : 'Deine Liste wird vorbereitet.'} {pollingEnded && 'Bitte prüfe den Status später erneut. Eine erneute Bestellung ist nicht nötig.'}
              </p>
              <button type="button" className="btn-secondary mt-6" onClick={() => void poll()}>Status erneut prüfen</button>
            </>
          )}

          <a
            href="/"
            className="inline-flex items-center gap-2 text-sm text-brand-400 hover:text-brand-300 mt-10 no-underline"
          >
            Zur Startseite
            <ArrowRight className="w-4 h-4" />
          </a>
        </div>
      </main>

      <footer className="lp-footer py-6">
        <div className="lp-container text-center text-xs text-slate-600">
          © {new Date().getFullYear()} LeadFactory · {companyFooterLine()}
        </div>
      </footer>
    </div>
  )
}
