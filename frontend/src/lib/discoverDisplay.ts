/** Human labels for Discover, independent of internal tracking tags. */
export function discoverJobName(config: Record<string, unknown>): string {
  const queries = Array.isArray(config.queries)
    ? config.queries.filter((q): q is string => typeof q === 'string' && !!q.trim()).map(q => q.trim())
    : []
  const legacyQuery = typeof config.query === 'string' ? config.query.trim() : ''
  const industries = [...new Set(queries.length ? queries : legacyQuery ? [legacyQuery] : [])]
  const title = industries.length > 2
    ? `${industries.slice(0, 2).join(' + ')} + ${industries.length - 2} weitere`
    : industries.join(' + ') || 'Unternehmenssuche'
  const region = typeof config.location === 'string' ? config.location.trim() : ''
  return region ? `${title} · ${region}` : title
}

export function discoverRunStatus(status: string, detail: Record<string, unknown>): string {
  if (status === 'failed') return 'Suche fehlgeschlagen'
  if (status === 'cancelled') return 'Suche abgebrochen'
  if (status === 'pending') return 'Suche wartet auf den Start'
  const reasons: Record<string, string> = {
    target_reached: 'Ziel dieses Suchlaufs erreicht',
    search_exhausted: 'Verfügbare Suchseiten durchsucht',
    request_budget_exhausted: 'Anfragelimit dieses Laufs erreicht',
  }
  const reason = typeof detail.stop_reason === 'string' ? reasons[detail.stop_reason] : undefined
  if (reason) return reason
  if (status === 'completed') return 'Suche abgeschlossen'
  if (status === 'running') return 'Suche wird verarbeitet'
  return 'Status wird aktualisiert'
}
