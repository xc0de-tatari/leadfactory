export type SeoSection = { title: string; body: string }
export type SeoFaq = { q: string; a: string }
export type RelatedLink = { slug: string; label: string }

export type SeoPageData = {
  slug: string
  keyword: string
  title: string
  h1: string
  meta_description: string
  category: string
  hub: string
  page_type: string
  priority: number
  industry?: string
  region?: string
  city?: string
  service?: string
  intro: string
  sections: SeoSection[]
  faq: SeoFaq[]
  related: RelatedLink[]
}

export type HubArticle = {
  slug: string
  title: string
  teaser: string
  tag: string
}

export type HubSection = {
  title: string
  intro?: string
  articles: HubArticle[]
}

export type HubCategory = {
  title: string
  kicker: string
  intro: string
  featured?: HubArticle[]
  sections: HubSection[]
}

export type HubsManifest = {
  overview: {
    title: string
    intro: string
    hubs: { slug: string; title: string; desc: string }[]
    featured?: HubArticle[]
  }
  branchen: HubCategory
  regionen: HubCategory
  loesungen: HubCategory
  ratgeber: HubCategory
}

export const WISSEN_CATEGORIES = ['branchen', 'regionen', 'loesungen', 'ratgeber'] as const
export type WissenCategory = (typeof WISSEN_CATEGORIES)[number]

export const WISSEN_HUB_LABELS: Record<WissenCategory, string> = {
  branchen: 'Branchen',
  regionen: 'Regionen',
  loesungen: 'Lösungen',
  ratgeber: 'Ratgeber',
}
