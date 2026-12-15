/** A run can rediscover existing records. Its persisted IDs, not creation tags, define its results. */
export function discoverResultIds(config?: Record<string, unknown>): number[] | null {
  const state = config?.discover
  if (!state || typeof state !== 'object' || !Array.isArray((state as Record<string, unknown>).lead_ids)) return null
  return [...new Set(((state as Record<string, unknown>).lead_ids as unknown[])
    .filter((id): id is number => typeof id === 'number' && Number.isSafeInteger(id) && id > 0))]
}

type GroupResult = { added: number; stats: { total: number; qualified: number; not_qualified: number } }
type GroupApi = {
  addLeadsToGroup: (groupId: number, ids: number[]) => Promise<GroupResult>
  syncLeadGroupFilter: (groupId: number) => Promise<GroupResult>
}
const groupWrites = new Map<number, Promise<GroupResult>>()

export async function linkDiscoverResults(api: GroupApi, groupId: number, config?: Record<string, unknown>): Promise<GroupResult> {
  const previous = groupWrites.get(groupId)
  const next = (async () => {
    // Completion polling and the results button can arrive together; serialize their inserts.
    if (previous) await previous.catch(() => {})
    const ids = discoverResultIds(config)
    return ids === null ? api.syncLeadGroupFilter(groupId) : api.addLeadsToGroup(groupId, ids)
  })()
  groupWrites.set(groupId, next)
  try { return await next } finally { if (groupWrites.get(groupId) === next) groupWrites.delete(groupId) }
}
