import type { SeoPageData } from './types'

let cache: Record<string, SeoPageData> | null = null
let loadPromise: Promise<Record<string, SeoPageData>> | null = null

async function loadPagesMap(): Promise<Record<string, SeoPageData>> {
  if (cache) return cache
  if (!loadPromise) {
    loadPromise = fetch('/seo/pages-top700.json')
      .then(r => {
        if (!r.ok) throw new Error('SEO pages not found')
        return r.json() as Promise<SeoPageData[]>
      })
      .then(pages => {
        cache = Object.fromEntries(pages.map(p => [p.slug, p]))
        return cache
      })
      .catch(error => { loadPromise = null; throw error })
  }
  return loadPromise
}

export function getSeoSlugFromPath(pathname: string): string | null {
  const m = pathname.replace(/\/$/, '').match(/^\/leads\/([a-z0-9-]+)$/)
  return m ? m[1] : null
}

export async function getSeoPage(slug: string): Promise<SeoPageData | undefined> {
  const map = await loadPagesMap()
  return map[slug]
}

export function preloadSeoPages(): void {
  void loadPagesMap().catch(() => { /* A later navigation can retry. */ })
}
