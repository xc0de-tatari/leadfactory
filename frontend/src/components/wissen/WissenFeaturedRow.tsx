import type { HubArticle } from '../../seo/types'
import WissenArticleCard from './WissenArticleCard'

type Props = {
  articles: HubArticle[]
  title?: string
}

export default function WissenFeaturedRow({ articles, title = 'Empfohlen' }: Props) {
  if (!articles.length) return null

  return (
    <section className="wissen-featured">
      <h2 className="wissen-featured-heading">{title}</h2>
      <div className="wissen-featured-grid">
        {articles.map(article => (
          <WissenArticleCard key={article.slug} article={article} variant="featured" />
        ))}
      </div>
    </section>
  )
}
