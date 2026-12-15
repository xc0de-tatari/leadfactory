import { discoverResultIds, linkDiscoverResults } from '../src/lib/discoverResults.ts'
function check(name: string, condition: boolean) { if (!condition) throw new Error(name); console.log(`OK ${name}`) }
const existingAndNew = { discover: { lead_ids: [10, 11, 11, -1, '13'], new_lead_ids: [11] } }
check('results include existing and newly inserted records', JSON.stringify(discoverResultIds(existingAndNew)) === '[10,11]')
check('empty run remains empty, distinct from legacy missing state', discoverResultIds({ discover: { lead_ids: [] } })?.length === 0 && discoverResultIds({}) === null)
let active = 0
let maxActive = 0
let tagSync = 0
const membership = new Set<number>()
const api = {
  async addLeadsToGroup(_groupId: number, ids: number[]) {
    active++; maxActive = Math.max(active, maxActive)
    await new Promise(resolve => setTimeout(resolve, 5))
    const before = membership.size
    ids.forEach(id => membership.add(id)); active--
    return { added: membership.size - before, stats: { total: membership.size, qualified: 0, not_qualified: membership.size } }
  },
  async syncLeadGroupFilter(_groupId: number) {
    tagSync++
    return { added: 0, stats: { total: 0, qualified: 0, not_qualified: 0 } }
  },
}
const calls = await Promise.all([linkDiscoverResults(api, 1, existingAndNew), linkDiscoverResults(api, 1, existingAndNew)])
check('overlapping completion and click serialized', maxActive === 1)
check('repeat group linking idempotent', calls[0].added === 2 && calls[1].added === 0 && membership.size === 2)
check('new discover state never falls back to tags', tagSync === 0)
await linkDiscoverResults(api, 1, { discover: { lead_ids: [] } })
check('empty run does not accidentally sync broad saved filters', tagSync === 0)
await linkDiscoverResults(api, 2, {})
check('legacy jobs retain tag synchronization', tagSync === 1)
