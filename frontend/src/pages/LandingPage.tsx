import { useCallback, useEffect, useState } from 'react'
import {
  ArrowRight, Check, ChevronRight, Menu, Sparkles, X,
} from 'lucide-react'
import homeAbstractBanner from '../assets/home-abstract-banner.jpg'
import Logo, { LogoMark } from '../components/Logo'
import LandingPricing from '../components/landing/LandingPricing'
import LandingDatabaseShop from '../components/landing/LandingDatabaseShop'
import { companyFooterLine } from '../legal/company'
import {
  FAQ_ITEMS,
  FEATURE_BLOCKS,
  HERO,
  LANDING_NAV,
  PERSONAS,
  PILLARS,
  PROOF_STRIP,
  SECTIONS,
  SEO_FOOTER_LINKS,
  TRUST_ITEMS,
  WORKFLOW_STEPS,
} from '../landing/landingData'

const APP_SIGNUP = '/app?signup=1'
const APP_LOGIN = '/app'

function scrollToId(id: string) {
  const el = document.getElementById(id)
  if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

function LandingNav({
  open,
  onToggle,
  onClose,
}: {
  open: boolean
  onToggle: () => void
  onClose: () => void
}) {
  return (
    <header className="lp-nav">
      <div className="lp-container lp-nav-inner">
        <a href="/" className="lp-nav-logo" aria-label="LeadFactory Startseite">
          <Logo showTagline={false} size="sm" />
        </a>

        <nav className="lp-nav-links hidden lg:flex" aria-label="Seiteninhalt">
          {LANDING_NAV.map(item => (
            <button
              key={item.id}
              type="button"
              className="lp-nav-link"
              onClick={() => scrollToId(item.id)}
            >
              {item.label}
            </button>
          ))}
        </nav>

        <div className="lp-nav-actions">
          <a href={APP_LOGIN} className="lp-btn-ghost hidden sm:inline-flex">
            Anmelden
          </a>
          <a href={APP_SIGNUP} className="btn-primary lp-btn-cta inline-flex items-center gap-2 text-sm">
            Konto erstellen
            <ArrowRight className="w-4 h-4" />
          </a>
          <button
            type="button"
            className="lp-nav-menu lg:hidden"
            onClick={onToggle}
            aria-expanded={open}
            aria-label={open ? 'Menü schließen' : 'Menü öffnen'}
          >
            {open ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {open && (
        <div className="lp-nav-mobile lg:hidden">
          {LANDING_NAV.map(item => (
            <button
              key={item.id}
              type="button"
              className="lp-nav-mobile-link"
              onClick={() => {
                scrollToId(item.id)
                onClose()
              }}
            >
              {item.label}
            </button>
          ))}
          <a href={APP_LOGIN} className="lp-btn-ghost w-full justify-center" onClick={onClose}>
            Anmelden
          </a>
        </div>
      )}
    </header>
  )
}

export default function LandingPage() {
  const [navOpen, setNavOpen] = useState(false)
  const [personaId, setPersonaId] = useState(PERSONAS[0].id)

  const activePersona = PERSONAS.find(p => p.id === personaId) ?? PERSONAS[0]

  useEffect(() => {
    document.documentElement.classList.add('lp-page')
    return () => document.documentElement.classList.remove('lp-page')
  }, [])

  useEffect(() => {
    const schema = {
      '@context': 'https://schema.org',
      '@graph': [
        {
          '@type': 'Organization',
          name: 'LeadFactory',
          url: 'https://leadfactory.example/',
          description:
            'Die B2B Revenue Engine für Deutschland: Discover, Lead Intelligence, Sales Hub und E-Mail-Sequenzen in einem Enterprise-Workspace.',
        },
        {
          '@type': 'SoftwareApplication',
          name: 'LeadFactory',
          applicationCategory: 'BusinessApplication',
          operatingSystem: 'Web',
          offers: [
            { '@type': 'Offer', name: 'Starter', price: '79', priceCurrency: 'EUR' },
            { '@type': 'Offer', name: 'Growth', price: '149', priceCurrency: 'EUR' },
            { '@type': 'Offer', name: 'Agency', price: '289', priceCurrency: 'EUR' },
          ],
        },
        {
          '@type': 'FAQPage',
          mainEntity: FAQ_ITEMS.map(({ q, a }) => ({
            '@type': 'Question',
            name: q,
            acceptedAnswer: { '@type': 'Answer', text: a },
          })),
        },
      ],
    }
    const el = document.createElement('script')
    el.type = 'application/ld+json'
    el.id = 'lp-schema'
    el.textContent = JSON.stringify(schema)
    document.head.appendChild(el)
    return () => el.remove()
  }, [])

  useEffect(() => {
    const onScroll = () => setNavOpen(false)
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  const onHashNav = useCallback(() => {
    const hash = window.location.hash.replace('#', '')
    if (hash) scrollToId(hash)
  }, [])

  useEffect(() => {
    onHashNav()
    window.addEventListener('hashchange', onHashNav)
    return () => window.removeEventListener('hashchange', onHashNav)
  }, [onHashNav])

  return (
    <div className="lp-root">
      <LandingNav open={navOpen} onToggle={() => setNavOpen(v => !v)} onClose={() => setNavOpen(false)} />

      {/* Hero */}
      <section className="lp-hero" aria-labelledby="lp-hero-title">
        <div className="lp-hero-bg" aria-hidden>
          <img
            src={homeAbstractBanner}
            alt=""
            className="lp-hero-img"
            loading="eager"
            decoding="async"
          />
          <div className="lp-hero-gradient" />
          <div className="lp-hero-grid" />
        </div>

        <div className="lp-container lp-hero-content">
          <div className="lp-hero-kicker">
            <Sparkles className="w-4 h-4" />
            {HERO.kicker}
          </div>
          <h1 id="lp-hero-title" className="lp-hero-title">
            {HERO.title}
            <span className="lp-hero-accent"> {HERO.titleAccent}</span>
          </h1>
          <p className="lp-hero-sub">
            {HERO.sub}
            <span className="block mt-3 text-slate-400">{HERO.subLine2}</span>
          </p>
          <div className="lp-hero-cta">
            <a href={APP_SIGNUP} className="btn-primary lp-hero-cta-primary inline-flex items-center gap-2">
              {HERO.ctaPrimary}
              <ArrowRight className="w-4 h-4" />
            </a>
            <a
              href="/datenbanken"
              className="btn-secondary inline-flex items-center gap-2"
            >
              Datenkatalog öffnen
              <ChevronRight className="w-4 h-4" />
            </a>
          </div>
          <ul className="lp-hero-trust" aria-label="Vertrauensmerkmale">
            {HERO.trust.map(t => (
              <li key={t}>
                <Check className="w-3.5 h-3.5 text-brand-400 shrink-0" />
                {t}
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* Proof strip */}
      <section className="lp-proof" aria-label="Kernfähigkeiten">
        <div className="lp-container lp-proof-grid">
          {PROOF_STRIP.map(item => (
            <div key={item.label} className="lp-proof-card">
              <p className="lp-proof-value">{item.value}</p>
              <p className="lp-proof-label">{item.label}</p>
              <p className="lp-proof-sub">{item.sub}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Product pillars */}
      <section id="produkt" className="lp-section">
        <div className="lp-container">
          <div className="lp-section-head">
            <p className="lp-kicker">{SECTIONS.product.kicker}</p>
            <h2 className="lp-h2">
              {SECTIONS.product.title} <span className="keynote-accent">{SECTIONS.product.accent}</span>
            </h2>
            <p className="lp-lead">{SECTIONS.product.lead}</p>
          </div>
          <div className="lp-pillar-grid">
            {PILLARS.map(({ icon: Icon, title, outcome, detail }) => (
              <article key={title} className="lp-pillar fancy-card-hover">
                <div className="lp-pillar-icon">
                  <Icon className="w-5 h-5 text-brand-400" />
                </div>
                <h3 className="lp-h3">{title}</h3>
                <p className="lp-pillar-outcome">{outcome}</p>
                <p className="lp-pillar-detail">{detail}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* Workflow */}
      <section id="workflow" className="lp-section lp-section--alt">
        <div className="lp-container">
          <div className="lp-section-head">
            <p className="lp-kicker">{SECTIONS.workflow.kicker}</p>
            <h2 className="lp-h2">{SECTIONS.workflow.title}</h2>
          </div>
          <ol className="lp-workflow">
            {WORKFLOW_STEPS.map(({ step, title, text }) => (
              <li key={step} className="lp-workflow-step">
                <span className="lp-workflow-num">{step}</span>
                <div>
                  <h3 className="lp-h3">{title}</h3>
                  <p className="lp-body">{text}</p>
                </div>
              </li>
            ))}
          </ol>
          <div className="lp-workflow-cta">
            <a href={APP_SIGNUP} className="btn-primary inline-flex items-center gap-2">
              {SECTIONS.workflow.cta}
              <ArrowRight className="w-4 h-4" />
            </a>
          </div>
        </div>
      </section>

      {/* Personas */}
      <section id="zielgruppen" className="lp-section">
        <div className="lp-container">
          <div className="lp-section-head">
            <p className="lp-kicker">{SECTIONS.personas.kicker}</p>
            <h2 className="lp-h2">{SECTIONS.personas.title}</h2>
          </div>
          <div className="lp-persona-tabs" role="tablist" aria-label="Zielgruppen">
            {PERSONAS.map(p => (
              <button
                key={p.id}
                type="button"
                role="tab"
                aria-selected={personaId === p.id}
                className={`lp-persona-tab ${personaId === p.id ? 'lp-persona-tab--active' : ''}`}
                onClick={() => setPersonaId(p.id)}
              >
                {p.label}
              </button>
            ))}
          </div>
          <div className="lp-persona-panel fancy-card" role="tabpanel">
            <h3 className="lp-h3 text-xl sm:text-2xl mb-4">{activePersona.headline}</h3>
            <ul className="lp-persona-bullets">
              {activePersona.bullets.map(b => (
                <li key={b}>
                  <Check className="w-4 h-4 text-brand-400 shrink-0 mt-0.5" />
                  <span>{b}</span>
                </li>
              ))}
            </ul>
            <a href={APP_SIGNUP} className="btn-primary mt-8 inline-flex items-center gap-2 text-sm">
              {activePersona.cta}
              <ArrowRight className="w-4 h-4" />
            </a>
          </div>
        </div>
      </section>

      {/* Features */}
      <section className="lp-section lp-section--alt">
        <div className="lp-container">
          <div className="lp-section-head">
            <p className="lp-kicker">{SECTIONS.features.kicker}</p>
            <h2 className="lp-h2">{SECTIONS.features.title}</h2>
          </div>
          <div className="lp-feature-grid">
            {FEATURE_BLOCKS.map(({ icon: Icon, title, body }) => (
              <article key={title} className="lp-feature">
                <Icon className="w-5 h-5 text-brand-400 mb-3" />
                <h3 className="lp-h3">{title}</h3>
                <p className="lp-body">{body}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* Trust */}
      <section id="vertrauen" className="lp-section">
        <div className="lp-container">
          <div className="lp-section-head">
            <p className="lp-kicker">{SECTIONS.trust.kicker}</p>
            <h2 className="lp-h2">{SECTIONS.trust.title}</h2>
          </div>
          <div className="lp-trust-grid">
            {TRUST_ITEMS.map(({ icon: Icon, title, text }) => (
              <article key={title} className="lp-trust-card fancy-card">
                <Icon className="w-5 h-5 text-brand-400 mb-3" />
                <h3 className="lp-h3">{title}</h3>
                <p className="lp-body">{text}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <LandingDatabaseShop />

      <LandingPricing />

      {/* FAQ */}
      <section id="faq" className="lp-section lp-section--alt">
        <div className="lp-container lp-faq-wrap">
          <div className="lp-section-head lp-faq-head">
            <p className="lp-kicker">FAQ</p>
            <h2 className="lp-h2">Häufige Fragen</h2>
          </div>
          <div className="lp-faq-list">
            {FAQ_ITEMS.map(({ q, a }) => (
              <details key={q} className="lp-faq-item fancy-card">
                <summary className="lp-faq-q">{q}</summary>
                <p className="lp-faq-a">{a}</p>
              </details>
            ))}
          </div>
        </div>
      </section>

      {/* Final CTA */}
      <section className="lp-cta-final">
        <div className="lp-container lp-cta-final-inner">
          <LogoMark className="w-14 h-14 text-brand-400/80 mb-6" />
          <h2 className="lp-h2 text-center max-w-2xl mx-auto">
            {SECTIONS.final.title}
            <span className="block keynote-accent mt-1">{SECTIONS.final.titleLine2}</span>
          </h2>
          <p className="lp-lead text-center max-w-xl mx-auto mt-3">
            {SECTIONS.final.sub}
          </p>
          <a
            href={APP_SIGNUP}
            className="btn-primary mt-8 inline-flex items-center gap-2 text-base px-8 py-3"
          >
            {SECTIONS.final.cta}
            <ArrowRight className="w-5 h-5" />
          </a>
        </div>
      </section>

      {/* Footer */}
      <footer className="lp-footer">
        <div className="lp-container">
          <div className="lp-footer-grid">
            <div className="lp-footer-brand">
              <Logo showTagline size="sm" />
              <p className="lp-footer-tagline mt-4">
                {SECTIONS.footer.tagline}
              </p>
            </div>
            <div>
              <p className="lp-footer-col-title">Produkt</p>
              <ul className="lp-footer-links">
                {SEO_FOOTER_LINKS.produkt.map(l => (
                  <li key={l.label}>
                    <a href={l.href}>{l.label}</a>
                  </li>
                ))}
              </ul>
            </div>
            <div>
              <p className="lp-footer-col-title">Zielgruppen</p>
              <ul className="lp-footer-links">
                {SEO_FOOTER_LINKS.zielgruppe.map(l => (
                  <li key={l.label}>
                    <a href={l.href}>{l.label}</a>
                  </li>
                ))}
              </ul>
            </div>
            <div>
              <p className="lp-footer-col-title">Rechtliches</p>
              <ul className="lp-footer-links">
                {SEO_FOOTER_LINKS.recht.map(l => (
                  <li key={l.label}>
                    <a href={l.href}>{l.label}</a>
                  </li>
                ))}
              </ul>
            </div>
          </div>
          <div className="lp-footer-bottom">
            <p className="lp-footer-legal-line">
              © {new Date().getFullYear()} LeadFactory · {companyFooterLine()}
            </p>
            <a href={APP_LOGIN} className="lp-footer-app-link">
              Zur App <ChevronRight className="w-4 h-4" />
            </a>
          </div>
        </div>
      </footer>
    </div>
  )
}
