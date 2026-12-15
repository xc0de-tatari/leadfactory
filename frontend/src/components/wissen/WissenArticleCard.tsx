import { ArrowRight } from 'lucide-react'
import type { HubArticle } from '../../seo/types'

type Props = {
  article: HubArticle
  variant?: 'default' | 'featured'
}

export default function WissenArticleCard({ article, variant = 'default' }: Props) {
  const featured = variant === 'featured'

  return (
    <a
      href={`/leads/${article.slug}`}
      className={`wissen-article-card fancy-card ${featured ? 'wissen-article-card--featured' : ''}`}
    >
      <span className="wissen-article-tag">{article.tag}</span>
      <h3 className="wissen-article-title">{article.title}</h3>
      <p className="wissen-article-teaser">{article.teaser}</p>
      <span className="wissen-article-cta">
        Weiterlesen
        <ArrowRight className="w-3.5 h-3.5" />
      </span>
    </a>
  )
}
