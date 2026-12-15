import assert from 'node:assert/strict'
import test from 'node:test'
import { createDiscoverRunFolder } from '../src/lib/discoverRunFolder.ts'
const now = new Date('2026-10-04T15:00:00Z')
const conflict = () => Object.assign(new Error('Name exists'), { status: 409, code: 'lead_group_name_conflict' })

test('same human selection creates separate run folder and tracking token', async () => {
  const create = async (data: { name: string; saved_filter: { tags: string[] } }) => data
  const first = await createDiscoverRunFolder(create, 'Logistik · München', now, 'aaaaaaaa-1111')
  const second = await createDiscoverRunFolder(create, 'Logistik · München', now, 'bbbbbbbb-2222')
  assert.notEqual(first.folder.name, second.folder.name)
  assert.notEqual(first.runTag, second.runTag)
  assert.match(first.folder.name, /^Logistik · München · 04\.10\.26, 17:00:00/)
})
test('retry conflicts bounded, changes name while keeping single run token', async () => {
  const attempts: { name: string; saved_filter: { tags: string[] } }[] = []
  const result = await createDiscoverRunFolder(async data => {
    attempts.push(data)
    if (attempts.length < 3) throw conflict()
    return { id: 42, ...data }
  }, 'X'.repeat(200), now, 'aaaaaaaa-1111')
  assert.equal(result.folder.id, 42)
  assert.equal(attempts.length, 3)
  assert.equal(new Set(attempts.map(a => a.name)).size, 3)
  assert.ok(attempts.every(a => a.name.length <= 120))
  assert.equal(new Set(attempts.map(a => a.saved_filter.tags[0])).size, 1)
})
test('third name conflict surfaces without unbounded loop', async () => {
  let calls = 0
  await assert.rejects(createDiscoverRunFolder(async () => { calls++; throw conflict() }, 'Test', now, 'nonce'), /Name exists/)
  assert.equal(calls, 3)
})
test('other errors are never retried or interpreted as existing folder', async () => {
  for (const error of [new Error('network'), Object.assign(new Error('unauthorized'), { status: 401 }), Object.assign(new Error('different conflict'), { status: 409, code: 'other_conflict' })]) {
    let calls = 0
    await assert.rejects(createDiscoverRunFolder(async () => { calls++; throw error }, 'Test', now, 'nonce'))
    assert.equal(calls, 1)
  }
})
