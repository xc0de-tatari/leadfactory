import type { AppTab } from './homeAgent'

/** Beim Hover Tab-Chunk vorladen — schnellerer Tab-Wechsel */
const loaders: Partial<Record<AppTab, () => Promise<unknown>>> = {
  home: () => import('../components/home/HomeHub'),
  sales: () => import('../components/SalesHub'),
  campaigns: () => import('../components/CampaignsHub'),
  collect: () => import('../components/CollectWizard'),
}

export function prefetchTab(tab: AppTab): void {
  loaders[tab]?.()
}
