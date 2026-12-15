import { apiFetchUrl } from './api'
import { ApiError } from './toast'

export type ShopQualityTier = 'basis' | 'email' | 'premium'

export interface ShopQualityTierMeta {
  id: ShopQualityTier
  label: string
  description: string
  recommended?: boolean
}

export interface ShopIndustryGroup {
  category: string
  industries: string[]
}

export interface ShopMeta {
  bundeslaender: string[]
  popular_industries: string[]
  industry_groups: ShopIndustryGroup[]
  all_industries: string[]
  quantity_presets: number[]
  min_quantity: number
  stripe_configured: boolean
  quality_tiers: ShopQualityTierMeta[]
  catalog_total_leads: number
  catalog_with_email: number
}

export interface ShopPreviewRow {
  company_name?: string | null
  city?: string | null
  bundesland?: string | null
  industry?: string | null
  has_email: boolean
  has_phone: boolean
  lead_score: number
}

export interface ShopQuote {
  industry: string
  bundesland?: string | null
  city?: string | null
  quality_tier: string
  quality_label: string
  quantity_requested: number
  available_count: number
  quantity_deliverable: number
  price_eur: number
  price_eur_cents: number
  per_lead_eur: number
  unit_price_eur: number
  can_checkout: boolean
  shortage: boolean
  preview: ShopPreviewRow[]
  min_quantity: number
  catalog_display: string
}

export interface ShopQuoteParams {
  industry: string
  bundesland?: string
  city?: string
  quantity: number
  quality_tier: ShopQualityTier
}

export interface ShopCheckoutParams extends ShopQuoteParams {
  checkout_request_id: string
  expected_price_eur_cents?: number
  terms_version: string
  terms_accepted: boolean
  immediate_delivery: boolean
  withdrawal_acknowledged: boolean
  customer_email: string
  customer_name?: string
  customer_company?: string
}

export interface ShopOrderStatus {
  order_number: string
  status: string
  customer_email: string
  industry: string
  bundesland?: string | null
  city?: string | null
  quality_tier: string
  quality_label: string
  quantity_deliverable: number
  price_eur: number
  download_ready: boolean
  confirmation_status?: string
  download_expires_at?: string | null
  download_token?: string | null
  error_message?: string | null
}

async function shopRequest<T>(path: string, options?: RequestInit): Promise<T> {
  const headers = new Headers(options?.headers)
  if (options?.body && !(options.body instanceof FormData)) {
    if (!headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
  }
  const res = await fetch(apiFetchUrl(path), { ...options, headers })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    const message =
      typeof err.message === 'string' && err.message && err.message !== 'Internal Server Error'
        ? err.message
        : typeof err.detail === 'string'
          ? err.detail
          : res.status >= 500
            ? 'Serverfehler bei der Live-Vorschau — bitte Seite neu laden.'
            : 'Anfrage fehlgeschlagen'
    throw new ApiError(message, { code: err.code ?? 'shop_error', status: res.status })
  }
  if (res.status === 204) return undefined as T
  return res.json()
}

export const shopApi = {
  getMeta: () => shopRequest<ShopMeta>('/api/shop/meta'),

  quote: (params: ShopQuoteParams) =>
    shopRequest<ShopQuote>('/api/shop/quote', {
      method: 'POST',
      body: JSON.stringify(params),
    }),

  checkout: (params: ShopCheckoutParams) =>
    shopRequest<{ checkout_url: string; order_number: string }>('/api/shop/checkout', {
      method: 'POST',
      body: JSON.stringify(params),
    }),

  orderStatus: (token: string) =>
    shopRequest<ShopOrderStatus>(`/api/shop/orders/${encodeURIComponent(token)}/status`),

  downloadUrl: (token: string, format: 'csv' | 'xlsx' | 'json' = 'csv') =>
    apiFetchUrl(`/api/shop/orders/${encodeURIComponent(token)}/download?format=${format}`),
}
