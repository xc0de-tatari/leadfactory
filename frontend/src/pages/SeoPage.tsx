import { useEffect } from 'react'
import { ArrowRight, Check, Database, Mail, Search, TrendingUp } from 'lucide-react'
import SeoLayout from '../components/seo/SeoLayout'
import type { SeoPageData } from '../seo/types'
import { WISSEN_HUB_LABELS, type WissenCategory } from '../seo/types'

const APP_SIGNUP = '/app?signup=1'

const SECTION_ICONS = [Database, Search, Mail, TrendingUp]

type Props = {
  page: SeoPageData
}

export default function SeoPage({ page }: Props) {
  const hubLabel = WISSEN_HUB_LABELS[page.hub as WissenCategory] ?? 'Wissen'
  const hubHref = `/wissen/${page.hub}`

  useEffect(() => {
    document.documentElement.classList.add('lp-page')
    document.title = page.title
    let meta = document.querySelector('meta[name="description"]')
    if (!meta) {
      meta = document.createElement('meta')
      meta.setAttribute('name', 'description')
      document.head.appendChild(meta)
    }
    meta.setAttribute('content', page.meta_description)

    const schema = {
      '@context': 'https://schema.org',
      '@graph': [
        {
          '@type': 'WebPage',
          name: page.h1,
          description: page.meta_description,
          url: `https://leadfactory.example/leads/${page.slug}`,
        },
        {
          '@type': 'FAQPage',
          mainEntity: page.faq.map(({ q, a }) => ({
            '@type': 'Question',
            name: q,
            acceptedAnswer: { '@type': 'Answer', text: a },
          })),
        },
      ],
    }
    const el = document.createElement('script')
    el.type = 'application/ld+json'
    el.id = 'seo-page-schema'
    el.textContent = JSON.stringify(schema)
    document.head.appendChild(el)

    return () => {
      document.documentElement.classList.remove('lp-page')
      document.getElementById('seo-page-schema')?.remove()
    }
  }, [page])

  const related = page.related ?? []

  return (
    <SeoLayout wide>
      <nav className="wissen-breadcrumb" aria-label="Brotkrumen">
        <a href="/wissen">Wissen</a>
        <span className="opacity-40">/</span>
        <a href={hubHref}>{hubLabel}</a>
      </nav>

      <section className="seo-hero">
        <div className="seo-hero-bg">
          <img src="/home-abstract-banner.jpg" alt="" className="seo-hero-img" />
          <div className="seo-hero-gradient" />
          <div className="lp-hero-grid" />
        </div>
        <div className="seo-hero-content">
          <p className="lp-hero-kicker">{hubLabel}</p>
          <h1 className="seo-hero-title">{page.h1}</h1>
          <p className="seo-hero-intro">{page.intro}</p>
          <div className="seo-hero-actions">
            <a href="/#datenbanken" className="btn-secondary inline-flex items-center gap-2 text-sm py-2.5">
              <Database className="w-4 h-4" />
              Datenbank-Shop
            </a>
            <a href={APP_SIGNUP} className="btn-primary inline-flex items-center gap-2 text-sm py-2.5">
              Plan sichern
              <ArrowRight className="w-4 h-4" />
            </a>
          </div>
        </div>
      </section>

      <div className="seo-pillar-grid">
        {page.sections.map((section, i) => {
          const Icon = SECTION_ICONS[i % SECTION_ICONS.length]
          return (
            <article key={section.title} className="seo-pillar fancy-card">
              <div className="seo-pillar-icon">
                <Icon className="w-5 h-5 text-brand-400" />
              </div>
              <h2 className="seo-pillar-title">{section.title}</h2>
              <p className="seo-pillar-body">{section.body}</p>
            </article>
          )
        })}
      </div>

      <section className="seo-faq-block">
        <h2 className="seo-block-title">Häufige Fragen</h2>
        <div className="seo-faq-list">
          {page.faq.map(item => (
            <details key={item.q} className="lp-faq-item fancy-card">
              <summary className="lp-faq-q">{item.q}</summary>
              <p className="lp-faq-a">{item.a}</p>
            </details>
          ))}
        </div>
      </section>

      {related.length > 0 && (
        <section className="seo-related-block">
          <h2 className="seo-block-title">Das könnte dich auch interessieren</h2>
          <div className="seo-related-grid">
            {related.map(link => (
              <a key={link.slug} href={`/leads/${link.slug}`} className="seo-related-card fancy-card">
                <span className="seo-related-label">{link.label}</span>
                <ArrowRight className="w-4 h-4 text-brand-400 opacity-60 group-hover:opacity-100 transition-opacity" />
              </a>
            ))}
          </div>
        </section>
      )}

      <section className="seo-final-cta fancy-card">
        <h2 className="seo-block-title mb-2">
          Bereit für {page.industry || 'B2B'}-Kontakte?
        </h2>
        <p className="seo-body mb-6">
          Konfiguriere deine Firmenliste im Shop — oder sichere dir einen Plan mit Discover,
          E-Mail-Sequenzen und Sales Hub in einem Workspace.
        </p>
        <ul className="seo-check-list mb-6">
          {['Sofort-Download als CSV', 'Google Business + Impressum', 'E-Mail-Sequenzen inklusive', 'KI-Assistent (Growth+)'].map(t => (
            <li key={t}><Check className="w-4 h-4 text-brand-400" />{t}</li>
          ))}
        </ul>
        <a href={APP_SIGNUP} className="btn-primary inline-flex items-center gap-2">
          Jetzt starten
          <ArrowRight className="w-4 h-4" />
        </a>
      </section>
    </SeoLayout>
  )
}
