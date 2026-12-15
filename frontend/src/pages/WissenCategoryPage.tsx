import { useEffect, useState } from 'react'
import { ArrowRight, ChevronRight } from 'lucide-react'
import SeoLayout from '../components/seo/SeoLayout'
import WissenArticleCard from '../components/wissen/WissenArticleCard'
import WissenFeaturedRow from '../components/wissen/WissenFeaturedRow'
import { getHubCategory } from '../seo/hubs'
import type { HubCategory, WissenCategory } from '../seo/types'
import { WISSEN_HUB_LABELS } from '../seo/types'

type Props = { category: WissenCategory }

export default function WissenCategoryPage({ category }: Props) {
  const [hub, setHub] = useState<HubCategory | null>(null)

  useEffect(() => {
    document.documentElement.classList.add('lp-page')
    void getHubCategory(category).then(data => {
      setHub(data ?? null)
      if (data) document.title = `${data.title} | LeadFactory`
    })
    return () => document.documentElement.classList.remove('lp-page')
  }, [category])

  if (!hub) {
    return (
      <SeoLayout wide>
        <div className="py-20 text-center text-slate-500 text-sm">Wird geladen…</div>
      </SeoLayout>
    )
  }

  return (
    <SeoLayout wide>
      <nav className="wissen-breadcrumb" aria-label="Brotkrumen">
        <a href="/wissen">Wissen</a>
        <ChevronRight className="w-3.5 h-3.5 opacity-50" />
        <span>{WISSEN_HUB_LABELS[category]}</span>
      </nav>

      <header className="wissen-category-header">
        <p className="lp-kicker mb-3">{hub.kicker}</p>
        <h1 className="wissen-category-title">{hub.title}</h1>
        <p className="wissen-category-intro">{hub.intro}</p>
      </header>

      {hub.featured && hub.featured.length > 0 && (
        <WissenFeaturedRow articles={hub.featured} title="Aktuelle Guides" />
      )}

      <div className="wissen-editorial">
        {hub.sections.map(section => (
          <section key={section.title} className="wissen-editorial-block">
            <div className="wissen-editorial-block-head">
              <h2 className="wissen-editorial-block-title">{section.title}</h2>
              {section.intro && (
                <p className="wissen-editorial-block-intro">{section.intro}</p>
              )}
            </div>
            <div className="wissen-editorial-articles">
              {section.articles.map(article => (
                <WissenArticleCard key={article.slug} article={article} />
              ))}
            </div>
          </section>
        ))}
      </div>

      <section className="wissen-bottom-cta fancy-card">
        <h2 className="text-lg font-semibold text-white mb-2">Praxis statt Theorie?</h2>
        <p className="text-sm text-slate-400 mb-5">
          Im Datenbank-Shop oder Workspace kannst du direkt mit Firmensuche,
          Vertrieb und E-Mail-Sequenzen starten.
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

      <div className="wissen-category-nav">
        {(['branchen', 'regionen', 'loesungen', 'ratgeber'] as WissenCategory[])
          .filter(c => c !== category)
          .map(c => (
            <a key={c} href={`/wissen/${c}`} className="wissen-category-nav-link">
              {WISSEN_HUB_LABELS[c]}
              <ChevronRight className="w-4 h-4" />
            </a>
          ))}
      </div>
    </SeoLayout>
  )
}
