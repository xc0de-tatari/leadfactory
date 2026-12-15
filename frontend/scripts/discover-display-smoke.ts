import assert from 'node:assert/strict'
import test from 'node:test'
import { discoverJobName, discoverRunStatus } from '../src/lib/discoverDisplay.ts'

test('failed Munich run title uses human query/location instead of internal tag', () => {
  assert.equal(discoverJobName({ query: 'Software', location: 'München', tags: ['lf-discover-1791137464004'] }), 'Software · München')
})
test('multi-industry runs summarize human industries and location', () => {
  assert.equal(discoverJobName({ queries: ['Software', 'Handwerk', 'Logistik'], query: 'Software', location: 'Berlin' }), 'Software + Handwerk + 1 weitere · Berlin')
})
test('empty query never exposes internal tag', () => {
  assert.equal(discoverJobName({ tags: ['lf-discover-secret'] }), 'Unternehmenssuche')
})
test('failed and cancelled do not claim to be processing, even with stale stop reasons', () => {
  assert.equal(discoverRunStatus('failed', { stop_reason: 'target_reached', provider_requests_used: 0 }), 'Suche fehlgeschlagen')
  assert.equal(discoverRunStatus('cancelled', {}), 'Suche abgebrochen')
})
test('completed and pending have accurate fallback labels', () => {
  assert.equal(discoverRunStatus('completed', {}), 'Suche abgeschlossen')
  assert.equal(discoverRunStatus('pending', {}), 'Suche wartet auf den Start')
  assert.equal(discoverRunStatus('running', {}), 'Suche wird verarbeitet')
  assert.equal(discoverRunStatus('completed', { stop_reason: 'request_budget_exhausted' }), 'Anfragelimit dieses Laufs erreicht')
})
