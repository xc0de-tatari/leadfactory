import type { HubCategory, HubsManifest, WissenCategory } from './types'
import { WISSEN_CATEGORIES } from './types'

let cache: HubsManifest | null = null
let loadPromise: Promise<HubsManifest> | null = null

export async function loadHubsManifest(): Promise<HubsManifest> {
  if (cache) return cache
  if (!loadPromise) {
    loadPromise = fetch('/seo/hubs.json')
      .then(r => {
        if (!r.ok) throw new Error('Hub manifest not found')
        return r.json() as Promise<HubsManifest>
      })
      .then(data => {
        cache = data
        return data
      })
  }
  return loadPromise
}

export function getWissenRoute(pathname: string): 'overview' | WissenCategory | null {
  const path = pathname.replace(/\/$/, '')
  if (path === '/wissen') return 'overview'
  const m = path.match(/^\/wissen\/(branchen|regionen|loesungen|ratgeber)$/)
  return m ? (m[1] as WissenCategory) : null
}

export function isLegacyThemenRoute(pathname: string): boolean {
  return pathname.replace(/\/$/, '') === '/themen'
}

export async function getHubCategory(slug: WissenCategory): Promise<HubCategory | undefined> {
  const manifest = await loadHubsManifest()
  return manifest[slug]
}

export function isWissenCategory(slug: string): slug is WissenCategory {
  return (WISSEN_CATEGORIES as readonly string[]).includes(slug)
}
