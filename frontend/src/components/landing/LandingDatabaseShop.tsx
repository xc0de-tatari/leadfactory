import { useEffect, useRef, useState } from 'react'
import { ArrowRight, Check, Database, Loader2, Search, ShoppingCart, Trash2 } from 'lucide-react'
import IndustrySelect from './IndustrySelect'
import { shopApi, type ShopMeta, type ShopQuote, type ShopQuoteParams, type ShopQualityTier } from '../../lib/shopApi'
import './databaseCatalog.css'
import ConsumerCheckoutConsent, { EMPTY_CONSUMER_CONSENT, CONSUMER_TERMS_VERSION } from '../ConsumerCheckoutConsent'
import { ApiError } from '../../lib/toast'

const CART_KEY = 'leadfactory.catalog.cart.v1'
type Cart = { params: ShopQuoteParams; quotedCents: number; checkoutRequestId?: string; checkoutFingerprint?: string }
const eur = (n: number) => n.toLocaleString('de-DE', { style: 'currency', currency: 'EUR' })
const number = (n: number) => n.toLocaleString('de-DE')
function savedCart(): Cart | null {
  try {
    const value = JSON.parse(localStorage.getItem(CART_KEY) || 'null')
    if (value && typeof value.params?.industry === 'string' && Number.isInteger(value.params.quantity)
      && value.params.quantity >= 5 && value.params.quantity <= 10000
      && ['basis', 'email', 'premium'].includes(value.params.quality_tier)
      && Number.isInteger(value.quotedCents)) return value
  } catch { /* Storage can be unavailable in private sessions. */ }
  return null
}

export default function LandingDatabaseShop() {
  const [meta, setMeta] = useState<ShopMeta | null>(null)
  const [metaError, setMetaError] = useState(false)
  const [industry, setIndustry] = useState('Handwerk')
  const [bundesland, setBundesland] = useState('')
  const [city, setCity] = useState('')
  const [quantity, setQuantity] = useState(100)
  const [qualityTier, setQualityTier] = useState<ShopQualityTier>('email')
  const [quote, setQuote] = useState<ShopQuote | null>(null)
  const [searched, setSearched] = useState<ShopQuoteParams | null>(null)
  const [cart, setCart] = useState<Cart | null>(savedCart)
  const [email, setEmail] = useState('')
  const [company, setCompany] = useState('')
  const [consent, setConsent] = useState(EMPTY_CONSUMER_CONSENT)
  const [loading, setLoading] = useState(false)
  const [paying, setPaying] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [cartNotice, setCartNotice] = useState<string | null>(null)
  const request = useRef(0)
  const params: ShopQuoteParams = { industry, bundesland: bundesland || undefined, city: city.trim() || undefined, quantity, quality_tier: qualityTier }
  const fresh = !!quote && JSON.stringify(params) === JSON.stringify(searched)

  function loadMeta() {
    setMetaError(false)
    shopApi.getMeta().then(setMeta).catch(() => setMetaError(true))
  }
  useEffect(loadMeta, [])
  useEffect(() => {
    try {
      if (cart) localStorage.setItem(CART_KEY, JSON.stringify(cart))
      else localStorage.removeItem(CART_KEY)
    } catch { /* Basket remains usable in memory. */ }
  }, [cart])
  useEffect(() => () => { request.current += 1 }, [])

  async function search() {
    const id = ++request.current
    setLoading(true)
    setError(null)
    setQuote(null)
    try {
      const result = await shopApi.quote(params)
      if (id === request.current) { setQuote(result); setSearched(params) }
    } catch (e) {
      if (id === request.current) setError(e instanceof Error ? e.message : 'Suche nicht möglich. Bitte erneut versuchen.')
    } finally { if (id === request.current) setLoading(false) }
  }

  async function checkout(event: React.FormEvent) {
    event.preventDefault()
    if (!cart || paying || !Object.values(consent).every(Boolean)) return
    setPaying(true)
    setCartNotice(null)
    try {
      const current = await shopApi.quote(cart.params)
      if (!current.can_checkout || current.quantity_deliverable !== cart.params.quantity) {
        setCartNotice(`Der Bestand hat sich geändert: ${number(current.available_count)} verfügbar. Bitte Auswahl erneut prüfen.`)
        return
      }
      if (current.price_eur_cents !== cart.quotedCents) {
        setCart({ ...cart, quotedCents: current.price_eur_cents })
        setCartNotice('Der Preis wurde aktualisiert. Bitte den neuen Betrag prüfen und erneut zur Zahlung gehen.')
        return
      }
      const body = { ...cart.params, customer_email: email.trim(), customer_company: company.trim() || undefined, expected_price_eur_cents: cart.quotedCents, ...consent, terms_version: CONSUMER_TERMS_VERSION }
      const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(JSON.stringify(body)))
      const fingerprint = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, '0')).join('')
      const requestId = cart.checkoutFingerprint === fingerprint && cart.checkoutRequestId ? cart.checkoutRequestId : crypto.randomUUID()
      const attemptedCart = { ...cart, checkoutRequestId: requestId, checkoutFingerprint: fingerprint }
      setCart(attemptedCart)
      // Persist before starting the request, including when the tab closes mid-request.
      try { localStorage.setItem(CART_KEY, JSON.stringify(attemptedCart)) } catch { /* In-memory retries remain safe. */ }
      const result = await shopApi.checkout({ ...body, checkout_request_id: requestId })
      const destination = new URL(result.checkout_url)
      if (destination.protocol !== 'https:' || destination.hostname !== 'checkout.stripe.com') throw new Error('Zahlungslink konnte nicht bestätigt werden.')
      window.location.assign(destination.href)
    } catch (e) {
      if (e instanceof ApiError && e.code === 'checkout_expired') setCart(previous => previous ? { ...previous, checkoutRequestId: undefined, checkoutFingerprint: undefined } : previous)
      setCartNotice(e instanceof Error ? e.message : 'Zahlung konnte nicht vorbereitet werden.')
    }
    finally { setPaying(false) }
  }

  return <section id="datenbanken" className="lp-section lf-catalog">
    <div className="lp-container">
      {import.meta.env.DEV && import.meta.env.VITE_CATALOG_DEMO === 'true' && <p className="lf-notice mb-6">Vorschau mit erfundenen Beispieldaten. Keine echten Zahlungen oder Kundendaten.</p>}
      <div className="lf-catalog-heading">
        <div><p className="lp-kicker"><Database size={16} /> DER DATENKATALOG</p>
          <h2 className="lp-h2">Passende Unternehmen.<br /><span className="keynote-accent">Eine klare Auswahl.</span></h2>
          <p className="lp-lead">Zielgruppe eingrenzen, Datenvorschau prüfen und deine Liste zusammenstellen.</p></div>
        <div className="lf-catalog-chip"><span /> Deutsche Unternehmensdaten</div>
      </div>
      <div className="lf-catalog-steps" aria-label="Bestellablauf"><span>01 · Zielgruppe finden</span><span>02 · Vorschau prüfen</span><span>03 · Warenkorb & Export</span></div>
      <div className="lf-catalog-layout">
        <div>
          <form className="lf-catalog-filter" onSubmit={e => { e.preventDefault(); void search() }}>
            <div className="lf-filter-grid">
              <div><label className="lp-shop-label">Branche</label>
                {meta ? <IndustrySelect value={industry} onChange={setIndustry} groups={meta.industry_groups} allIndustries={meta.all_industries} /> : <p className="lf-muted">{metaError ? 'Katalog derzeit nicht erreichbar.' : 'Katalog wird geladen…'}</p>}
                {metaError && <button type="button" onClick={loadMeta} className="lf-text-button">Erneut laden</button>}</div>
              <div><label className="lp-shop-label" htmlFor="shop-state">Bundesland</label><select id="shop-state" className="lp-shop-input" value={bundesland} onChange={e => setBundesland(e.target.value)}><option value="">Ganz Deutschland</option>{meta?.bundeslaender.map(bl => <option key={bl}>{bl}</option>)}</select></div>
              <div><label className="lp-shop-label" htmlFor="shop-city">Stadt</label><input id="shop-city" className="lp-shop-input" value={city} onChange={e => setCity(e.target.value)} placeholder="Alle Städte" maxLength={120} /></div>
            </div>
            <div className="lf-filter-grid lf-filter-bottom">
              <div><label className="lp-shop-label" htmlFor="shop-quality">Enthaltene Daten</label><select id="shop-quality" className="lp-shop-input" value={qualityTier} onChange={e => setQualityTier(e.target.value as ShopQualityTier)}><option value="basis">Basis · Unternehmensdaten</option><option value="email">Mit E-Mail · veröffentlichte Kontaktadresse</option><option value="premium">Premium · E-Mail, Telefon & Geschäftsführung</option></select></div>
              <div><label className="lp-shop-label" htmlFor="shop-quantity">Gewünschte Datensätze</label><input id="shop-quantity" className="lp-shop-input" type="number" min={meta?.min_quantity ?? 5} max={10000} step={1} required value={Number.isNaN(quantity) ? '' : quantity} onChange={e => setQuantity(e.target.valueAsNumber)} /></div>
              <button type="submit" className="btn-primary lf-search-button" disabled={!meta || loading || paying}>{loading ? <Loader2 size={17} className="animate-spin" /> : <Search size={17} />}{loading ? 'Bestand wird geprüft' : 'Datensätze finden'}</button>
            </div>
          </form>
          <div className="lf-results" aria-live="polite" aria-busy={loading}>
            {error ? <div className="lf-empty" role="alert"><h3>Suche nicht verfügbar</h3><p>{error}</p></div> : !quote ? <div className="lf-empty"><Database size={32} /><h3>{loading ? 'Wir prüfen deine Auswahl' : 'Deine nächste Zielgruppe beginnt hier'}</h3><p>Wähle Branche und Region. Du siehst den tatsächlichen Bestand und eine geschützte Datenvorschau vor dem Kauf.</p></div> : <>
              <div className="lf-results-head"><div><strong>{number(quote.available_count)}</strong> passende Unternehmen<p>{quote.industry} · {quote.city || quote.bundesland || 'Deutschland'}</p></div><span className="lf-catalog-chip">Datenvorschau</span></div>
              {!fresh && <p className="lf-notice">Filter geändert. Bitte erneut suchen, um Bestand und Preis zu aktualisieren.</p>}
              {quote.preview.length ? <div className="lf-table-scroll"><table className="lf-preview"><caption className="lf-sr-only">Geschützte Vorschau der gefundenen Unternehmen</caption><thead><tr><th>Unternehmen</th><th>Standort</th><th>Branche</th><th>E-Mail</th><th>Telefon</th></tr></thead><tbody>{quote.preview.map((row, i) => <tr key={i}><td><strong>{row.company_name || 'Unternehmen'}</strong><small>Name vor Kauf geschützt</small></td><td>{row.city || row.bundesland || '–'}</td><td>{row.industry || '–'}</td><td>{row.has_email ? <span className="lf-available"><Check size={14} /> vorhanden</span> : '–'}</td><td>{row.has_phone ? <span className="lf-available"><Check size={14} /> vorhanden</span> : '–'}</td></tr>)}</tbody></table></div> : <div className="lf-empty"><h3>Keine passenden Datensätze</h3><p>Erweitere die Region oder wähle eine andere Branche.</p></div>}
              <div className="lf-results-footer"><span>Vorschau von bis zu 5 Datensätzen · Kontaktfelder bleiben geschützt.</span><span>E-Mail vorhanden bedeutet keine Versandfreigabe.</span></div>
              <div className="lf-quote"><div><span>{number(quote.quantity_requested)} Datensätze · {quote.quality_label}</span><strong>{eur(quote.price_eur)}</strong><small>{eur(quote.per_lead_eur)} je Datensatz · inkl. MwSt. · Einmalkauf</small></div><button className="btn-primary" disabled={!fresh || !quote.can_checkout || paying} onClick={() => { setCart({ params: searched!, quotedCents: quote.price_eur_cents }); setCartNotice('Auswahl im Warenkorb. Vor der Zahlung prüfen wir Bestand und Preis erneut.') }}><ShoppingCart size={16} />{cart ? 'Warenkorb aktualisieren' : 'In den Warenkorb'}<ArrowRight size={16} /></button></div>
              {quote.shortage && <p className="lf-notice">Die gewünschte Menge ist nicht verfügbar. Bitte höchstens {number(quote.available_count)} Datensätze wählen und erneut suchen. Es wird keine unvollständige Liste berechnet.</p>}
            </>}
          </div>
        </div>
        <aside className="lf-basket" aria-label="Warenkorb"><div className="lf-basket-title"><ShoppingCart size={19} /><h3>Dein Warenkorb</h3><span>{cart ? '1' : '0'}</span></div>
          {cart ? <><div className="lf-basket-item"><div><strong>{cart.params.industry}</strong><p>{cart.params.city || cart.params.bundesland || 'Deutschland'}</p><p>{number(cart.params.quantity)} Datensätze · {cart.params.quality_tier === 'basis' ? 'Basis' : cart.params.quality_tier === 'email' ? 'Mit E-Mail' : 'Premium'}</p></div><button type="button" disabled={paying} aria-label="Auswahl aus Warenkorb entfernen" onClick={() => { setCart(null); setCartNotice(null) }}><Trash2 size={16} /></button></div><div className="lf-basket-total"><span>Gesamtpreis</span><strong>{eur(cart.quotedCents / 100)}</strong></div><p className="lf-muted">Bruttopreis inklusive gesetzlicher Umsatzsteuer. Einmalige Zahlung, keine Versandkosten.</p>
          <form onSubmit={e => void checkout(e)}><label htmlFor="shop-email" className="lp-shop-label">E-Mail für deine Bestellung</label><input id="shop-email" className="lp-shop-input" type="email" required maxLength={320} autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="name@unternehmen.de" /><label htmlFor="shop-company" className="lp-shop-label lf-company-label">Unternehmen (optional)</label><input id="shop-company" className="lp-shop-input" maxLength={200} autoComplete="organization" value={company} onChange={e => setCompany(e.target.value)} placeholder="Dein Unternehmen" />
            <div className="mt-5"><ConsumerCheckoutConsent value={consent} onChange={setConsent} /></div>
            <button className="btn-primary lf-checkout" type="submit" disabled={!meta?.stripe_configured || paying || !Object.values(consent).every(Boolean)}>{paying ? <Loader2 className="animate-spin" size={16} /> : <ArrowRight size={16} />}{paying ? 'Bestellung wird geprüft' : 'Weiter zur sicheren Zahlung'}</button>
          </form>{!meta?.stripe_configured && <p className="lf-notice">Zahlung derzeit nicht verfügbar. Deine Auswahl bleibt in diesem Browser gespeichert.</p>}</> : <div className="lf-empty lf-empty-basket"><Database size={28} /><p>Prüfe eine Zielgruppe und lege deine Auswahl hier ab.</p></div>}
          {cartNotice && <p className="lf-notice" role="status">{cartNotice}</p>}
          <ul className="lf-basket-details"><li><Check size={15} /> CSV, Excel & JSON exportieren</li><li><Check size={15} /> Download nach bestätigter Zahlung</li><li><Check size={15} /> Kein zusätzliches Abonnement</li></ul><p className="lf-muted">Gekaufte Kontaktdaten erteilen keine Einwilligung für Werbe-E-Mails. Prüfe vor einer Kampagne die zulässige Nutzung.</p>
        </aside>
      </div>
    </div>
  </section>
}
