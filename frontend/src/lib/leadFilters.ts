import type { LeadFilters } from './api'

/** POST /export/prepare erwartet Listen (Bundesland, Branche, …) — GET nutzt Komma-Strings. */
export function normalizeLeadFiltersForExport(
  filters: LeadFilters,
): Omit<LeadFilters, 'page' | 'page_size' | 'lead_ids'> {
  const { page: _p, page_size: _s, lead_ids: _l, ...rest } = filters

  const toList = (value?: string | string[]): string[] | undefined => {
    if (value === undefined || value === null || value === '') return undefined
    const items = (Array.isArray(value) ? value : [value])
      .map(v => String(v).trim())
      .filter(Boolean)
    return items.length ? items : undefined
  }

  return {
    ...rest,
    bundesland: toList(rest.bundesland as string | string[] | undefined) as LeadFilters['bundesland'],
    industry: toList(rest.industry as string | string[] | undefined) as LeadFilters['industry'],
    city: toList(rest.city as string | string[] | undefined) as LeadFilters['city'],
    status: toList(rest.status as string | string[] | undefined) as LeadFilters['status'],
  }
}
