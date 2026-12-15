import type { Session, SupabaseClient } from '@supabase/supabase-js'

/** Auth-Parameter aus URL entfernen (Hash / ?code=), ohne Reload. */
export function stripAuthParamsFromUrl(): void {
  if (typeof window === 'undefined') return
  const url = new URL(window.location.href)
  const hadSearch =
    url.searchParams.has('code')
    || url.searchParams.has('error')
    || url.searchParams.has('error_description')
  const hadHash = url.hash.includes('access_token') || url.hash.includes('error')
  if (!hadSearch && !hadHash) return
  url.searchParams.delete('code')
  url.searchParams.delete('error')
  url.searchParams.delete('error_description')
  url.hash = ''
  window.history.replaceState({}, document.title, `${url.pathname}${url.search}`)
}

function readOAuthError(): string | null {
  if (typeof window === 'undefined') return null
  const hash = new URLSearchParams(window.location.hash.replace(/^#/, ''))
  const query = new URLSearchParams(window.location.search)
  const err = hash.get('error_description') || hash.get('error') || query.get('error_description') || query.get('error')
  // URLSearchParams already decodes percent escapes and plus signs.
  return err || null
}

/**
 * Nach E-Mail-Bestätigung / Magic Link: Session aus URL holen (PKCE ?code= oder Hash).
 */
export async function establishSessionFromRedirect(
  sb: SupabaseClient,
): Promise<{ session: Session | null; oauthError: string | null }> {
  const oauthError = readOAuthError()
  if (oauthError) {
    stripAuthParamsFromUrl()
    return { session: null, oauthError }
  }

  // detectSessionInUrl owns both implicit and PKCE callbacks. Exchanging the
  // single-use code here a second time races the SDK's initialization.
  const { error: initializationError } = await sb.auth.initialize()
  if (initializationError) {
    stripAuthParamsFromUrl()
    return { session: null, oauthError: initializationError.message }
  }
  const { data, error } = await sb.auth.getSession()
  stripAuthParamsFromUrl()
  return { session: data.session, oauthError: error?.message ?? null }
}

export function metadataCompanyName(session: Session | null): string {
  const meta = session?.user?.user_metadata as Record<string, unknown> | undefined
  const raw = meta?.company_name
  return typeof raw === 'string' ? raw.trim() : ''
}

export function metadataDisplayName(session: Session | null): string {
  const meta = session?.user?.user_metadata as Record<string, unknown> | undefined
  const raw = meta?.full_name ?? meta?.display_name ?? meta?.name
  return typeof raw === 'string' ? raw.trim() : ''
}

const RECOVERY_KEY = 'leadfactory.passwordRecovery'

export function isPasswordRecovery(): boolean {
  if (typeof window === 'undefined') return false
  const query = new URLSearchParams(window.location.search)
  const hash = new URLSearchParams(window.location.hash.replace(/^#/, ''))
  if (query.get('recovery') === '1' || hash.get('type') === 'recovery') return true
  try { return sessionStorage.getItem(RECOVERY_KEY) === '1' } catch { return false }
}

export function setPasswordRecovery(active: boolean): void {
  try {
    if (active) sessionStorage.setItem(RECOVERY_KEY, '1')
    else sessionStorage.removeItem(RECOVERY_KEY)
  } catch { /* URL marker still supports recovery with storage disabled. */ }
  if (!active && typeof window !== 'undefined') {
    const url = new URL(window.location.href)
    url.searchParams.delete('recovery')
    window.history.replaceState({}, document.title, `${url.pathname}${url.search}${url.hash}`)
  }
}
