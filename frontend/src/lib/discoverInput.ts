/** Shared validation for the Discover form and its offline regression checks. */
export const DISCOVER_MAX_TARGET = 600
export const DISCOVER_RUN_RAW_LIMIT = 600

export function normalizeDiscoverQueries(values: string[]): string[] {
  const unique = new Map<string, string>()
  for (const entry of values.flatMap(value => value.split(/[,;\n]+/))) {
    const value = entry.trim()
    if (!value) continue
    if (value.length < 2 || value.length > 120 || /[\u0000-\u001f]/.test(value)) {
      throw new Error('Jede Branche muss zwischen 2 und 120 Zeichen enthalten.')
    }
    const key = value.toLocaleLowerCase('de')
    if (!unique.has(key)) unique.set(key, value)
  }
  if (unique.size > 10) throw new Error('Pro Suchlauf sind bis zu zehn Branchen möglich.')
  return [...unique.values()]
}

export function validateDiscoverInput(queries: string[], draft: string, location: string, target: number) {
  const selected = normalizeDiscoverQueries([...queries, draft])
  if (!selected.length) throw new Error('Bitte mindestens eine Branche auswählen.')
  const region = location.trim()
  if (region.length < 2 || region.length > 120 || /[\u0000-\u001f]/.test(region)) {
    throw new Error('Bitte eine Stadt oder Region zwischen 2 und 120 Zeichen angeben.')
  }
  if (!Number.isInteger(target) || target < 1 || target > DISCOVER_MAX_TARGET) {
    throw new Error('Die Suchmenge muss zwischen 1 und 600 liegen.')
  }
  return { queries: selected, location: region, target, currentRunCeiling: Math.min(target, DISCOVER_RUN_RAW_LIMIT) }
}
