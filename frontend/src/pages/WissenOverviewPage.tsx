import { useEffect, useState } from 'react'
import { ArrowRight, BookOpen, Building2, MapPin, Sparkles } from 'lucide-react'
import SeoLayout from '../components/seo/SeoLayout'
import WissenFeaturedRow from '../components/wissen/WissenFeaturedRow'
import { loadHubsManifest } from '../seo/hubs'
import type { HubsManifest } from '../seo/types'

const HUB_ICONS: Record<string, typeof Building2> = {
  branchen: Building2,
  regionen: MapPin,
  loesungen: Sparkles,
  ratgeber: BookOpen,
}

export default function WissenOverviewPage() {
  const [manifest, setManifest] = useState<HubsManifest | null>(null)

  useEffect(() => {
    document.documentElement.classList.add('lp-page')
    document.title = 'Wissen für B2B in Deutschland | LeadFactory'
    void loadHubsManifest().then(setManifest)
    return () => document.documentElement.classList.remove('lp-page')
  }, [])

  const overview = manifest?.overview

  return (
    <SeoLayout wide>
      <section className="wissen-hero">
        <div className="wissen-hero-bg">
          <img src="/home-abstract-banner.jpg" alt="" className="wissen-hero-img" />
          <div className="wissen-hero-gradient" />
          <div className="lp-hero-grid" />
        </div>
        <div className="wissen-hero-content">
          <p className="lp-hero-kicker">Wissen · Deutschland</p>
          <h1 className="wissen-hero-title">
            {overview?.title ?? 'Wissen für B2B in Deutschland'}
          </h1>
          <p className="wissen-hero-intro">
            {overview?.intro ??
              'Guides, Brancheneinordnungen und Praxiswissen — für Vertrieb, Marketing und Geschäftsführung.'}
          </p>
        </div>
      </section>

      {overview?.featured && overview.featured.length > 0 && (
        <WissenFeaturedRow articles={overview.featured} title="Neu im Wissensbereich" />
      )}

      <div className="wissen-hub-grid">
        {(overview?.hubs ?? []).map(hub => {
          const Icon = HUB_ICONS[hub.slug] ?? BookOpen
          return (
            <a key={hub.slug} href={`/wissen/${hub.slug}`} className="wissen-hub-card fancy-card group">
              <div className="wissen-hub-card-icon">
                <Icon className="w-5 h-5 text-brand-400" />
              </div>
              <h2 className="wissen-hub-card-title">{hub.title}</h2>
              <p className="wissen-hub-card-desc">{hub.desc}</p>
              <span className="wissen-hub-card-link">
                Bereich öffnen
                <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-0.5" />
              </span>
            </a>
          )
        })}
      </div>

      <section className="wissen-bottom-cta fancy-card">
        <h2 className="text-lg font-semibold text-white mb-2">Direkt loslegen?</h2>
        <p className="text-sm text-slate-400 mb-5">
          Im Datenbank-Shop konfigurierst du Firmenlisten nach Branche und Region —
          oder sicherst dir einen Plan mit Discover, Vertrieb und E-Mail-Sequenzen.
        </p>
        <div className="flex flex-wrap gap-3">
          <a href="/#datenbanken" className="btn-secondary text-sm inline-flex items-center gap-2 py-2">
            Datenbank-Shop
          </a>
          <a href="/app?signup=1" className="btn-primary text-sm inline-flex items-center gap-2 py-2">
            Plan sichern
            <ArrowRight className="w-4 h-4" />
          </a>
        </div>
      </section>
    </SeoLayout>
  )
}
