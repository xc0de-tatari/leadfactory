type FolderPayload = { name: string; saved_filter: { tags: string[] } }

/** One fresh folder per run. Never reuse a same-named folder from another run. */
export async function createDiscoverRunFolder<T>(
  create: (payload: FolderPayload) => Promise<T>,
  baseName: string,
  now = new Date(),
  nonce = crypto.randomUUID(),
): Promise<{ folder: T; runTag: string }> {
  const stamp = new Intl.DateTimeFormat('de-DE', {
    timeZone: 'Europe/Berlin', day: '2-digit', month: '2-digit', year: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false,
  }).format(now)
  const discriminator = nonce.replace(/-/g, '').slice(0, 8)
  const runTag = `lf-discover-${now.getTime()}-${nonce}`
  for (let attempt = 0; attempt < 3; attempt++) {
    const suffix = ` · ${stamp} · ${discriminator}${attempt ? `-${attempt + 1}` : ''}`
    const name = (baseName.trim() || 'Unternehmenssuche').slice(0, 120 - suffix.length) + suffix
    try {
      const folder = await create({ name, saved_filter: { tags: [runTag] } })
      return { folder, runTag }
    } catch (error) {
      const conflict = error !== null && typeof error === 'object' && 'status' in error && error.status === 409
        && 'code' in error && error.code === 'lead_group_name_conflict'
      if (!conflict || attempt === 2) throw error
    }
  }
  throw new Error('Ergebnisordner konnte nicht erstellt werden.')
}
