import { ArrowRight, ChevronRight } from 'lucide-react'
import Logo from '../Logo'
import { companyFooterLine } from '../../legal/company'

const APP_SIGNUP = '/app?signup=1'
const APP_LOGIN = '/app'

type Props = {
  children: React.ReactNode
  /** Breiteres Layout für Hub-Seiten */
  wide?: boolean
}

export default function SeoLayout({ children, wide }: Props) {
  return (
    <div className="lp-root min-h-screen flex flex-col seo-root">
      <header className="lp-nav border-b border-slate-800/60">
        <div className="lp-container lp-nav-inner">
          <a href="/" className="lp-nav-logo">
            <Logo showTagline={false} size="sm" />
          </a>
          <nav className="lp-nav-links hidden md:flex gap-6" aria-label="Hauptnavigation">
            <a href="/#datenbanken" className="lp-nav-link text-sm">Datenbank-Shop</a>
            <a href="/#preise" className="lp-nav-link text-sm">Pläne</a>
            <a href="/wissen" className="lp-nav-link text-sm">Wissen</a>
          </nav>
          <div className="lp-nav-actions">
            <a href={APP_LOGIN} className="lp-btn-ghost hidden sm:inline-flex text-sm">Anmelden</a>
            <a href={APP_SIGNUP} className="btn-primary lp-btn-cta inline-flex items-center gap-2 text-sm">
              Starten
              <ArrowRight className="w-4 h-4" />
            </a>
          </div>
        </div>
      </header>

      <main className={`flex-1 lp-container py-8 sm:py-12 ${wide ? 'max-w-5xl' : 'max-w-3xl'} mx-auto w-full`}>
        {children}
      </main>

      <footer className="lp-footer mt-auto">
        <div className="lp-container">
          <div className="lp-footer-grid">
            <div className="lp-footer-brand">
              <Logo showTagline size="sm" />
              <p className="lp-footer-tagline mt-4">
                B2B Leads, Discover, Sales Hub & E-Mail-Sequenzen — Made in Germany.
              </p>
            </div>
            <div>
              <p className="lp-footer-col-title">Wissen</p>
              <ul className="lp-footer-links">
                <li><a href="/wissen">Übersicht</a></li>
                <li><a href="/wissen/branchen">Branchen</a></li>
                <li><a href="/wissen/regionen">Regionen</a></li>
                <li><a href="/wissen/loesungen">Lösungen</a></li>
                <li><a href="/wissen/ratgeber">Ratgeber</a></li>
              </ul>
            </div>
            <div>
              <p className="lp-footer-col-title">Produkt</p>
              <ul className="lp-footer-links">
                <li><a href="/#datenbanken">Datenbank-Shop</a></li>
                <li><a href="/#preise">Pläne & Preise</a></li>
                <li><a href="/leads/firmenadressen-kaufen">Firmenadressen</a></li>
                <li><a href="/leads/e-mail-marketing-b2b">E-Mail Marketing B2B</a></li>
              </ul>
            </div>
            <div>
              <p className="lp-footer-col-title">Rechtliches</p>
              <ul className="lp-footer-links">
                <li><a href="/impressum">Impressum</a></li>
                <li><a href="/datenschutz">Datenschutz</a></li>
                <li><a href="/agb">AGB</a></li>
              </ul>
            </div>
          </div>
          <div className="lp-footer-bottom">
            <p className="lp-footer-legal-line">
              © {new Date().getFullYear()} LeadFactory · {companyFooterLine()}
            </p>
            <a href="/" className="lp-footer-app-link">
              Startseite <ChevronRight className="w-4 h-4" />
            </a>
          </div>
        </div>
      </footer>
    </div>
  )
}
