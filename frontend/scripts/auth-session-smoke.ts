import assert from 'node:assert/strict'
import test from 'node:test'
import type { SupabaseClient, Session } from '@supabase/supabase-js'
import { establishSessionFromRedirect, isPasswordRecovery, setPasswordRecovery } from '../src/lib/authSession.ts'

function browser(url: string) {
  const storage = new Map<string, string>()
  const state = { location: new URL(url), history: { replaceState: (_a: unknown, _b: unknown, value: string) => {
    state.location = new URL(value, state.location)
  } } }
  Object.assign(globalThis, { window: state, document: { title: 'Test' }, sessionStorage: {
    getItem: (key: string) => storage.get(key) ?? null,
    setItem: (key: string, value: string) => storage.set(key, value),
    removeItem: (key: string) => storage.delete(key),
  } })
  return state
}

function client(initializationError: { message: string } | null = null) {
  let initialized = 0
  let sessions = 0
  const session = { access_token: 'test-session' } as Session
  const sb = { auth: {
    initialize: async () => { initialized++; return { error: initializationError } },
    getSession: async () => { sessions++; return { data: { session }, error: null } },
    exchangeCodeForSession: async () => { throw new Error('Duplicate code exchange is forbidden') },
  } } as unknown as SupabaseClient
  return { sb, session, counts: () => ({ initialized, sessions }) }
}

test('PKCE initialization belongs to SDK; callback code removed without losing plan', async () => {
  const state = browser('https://example.test/app?code=single-use&plan=growth')
  const c = client()
  assert.deepEqual(await establishSessionFromRedirect(c.sb), { session: c.session, oauthError: null })
  assert.deepEqual(c.counts(), { initialized: 1, sessions: 1 })
  assert.equal(state.location.search, '?plan=growth')
})

test('callback errors are decoded once, including literal percent and plus', async () => {
  browser('https://example.test/app#error_description=100%25%20expired%2Blink&error=access_denied')
  const c = client()
  assert.equal((await establishSessionFromRedirect(c.sb)).oauthError, '100% expired+link')
  assert.deepEqual(c.counts(), { initialized: 0, sessions: 0 })
})

test('invalid or expired callback does not accept an old session', async () => {
  const state = browser('https://example.test/app?code=expired')
  const c = client({ message: 'Link expired' })
  assert.deepEqual(await establishSessionFromRedirect(c.sb), { session: null, oauthError: 'Link expired' })
  assert.equal(c.counts().sessions, 0)
  assert.equal(state.location.search, '')
})

test('implicit recovery survives URL token removal and is cleared on completion', async () => {
  const state = browser('https://example.test/app#access_token=test&type=recovery')
  assert.equal(isPasswordRecovery(), true)
  setPasswordRecovery(true)
  await establishSessionFromRedirect(client().sb)
  assert.equal(state.location.hash, '')
  assert.equal(isPasswordRecovery(), true)
  setPasswordRecovery(false)
  assert.equal(isPasswordRecovery(), false)
})

test('explicit recovery marker persists through PKCE and clears without dropping plan', async () => {
  const state = browser('https://example.test/app?recovery=1&code=test&plan=agency')
  assert.equal(isPasswordRecovery(), true)
  await establishSessionFromRedirect(client().sb)
  assert.equal(isPasswordRecovery(), true)
  setPasswordRecovery(false)
  assert.equal(state.location.search, '?plan=agency')
})
