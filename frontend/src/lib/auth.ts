/** Enterprise Auth — Supabase JWT + Header-Dev-Modus. */

const TOKEN_KEY = 'leadfactory_access_token'
const TENANT_SLUG_KEY = 'leadfactory_active_tenant_slug'

function resolveAuthMode(): string {
  const raw = (import.meta.env.VITE_AUTH_MODE as string | undefined)?.trim().toLowerCase()
  if (raw === 'jwt' || raw === 'header') return raw
  // Production-Build ohne gesetztes VITE_AUTH_MODE → Login-Pflicht
  return import.meta.env.PROD ? 'jwt' : 'header'
}

export const AUTH_MODE = resolveAuthMode()
let effectiveAuthMode = AUTH_MODE

/** Server may require JWT even when a local build omitted VITE_AUTH_MODE. */
export function applyServerAuthMode(mode: string): void {
  if (mode === 'jwt') effectiveAuthMode = 'jwt'
}
export const DEFAULT_TENANT_SLUG =
  (import.meta.env.VITE_TENANT_SLUG as string | undefined) ?? 'demo'

/** @deprecated Nutze getActiveTenantSlug() */
export const TENANT_SLUG = DEFAULT_TENANT_SLUG

export function getAccessToken(): string | null {
  if (effectiveAuthMode !== 'jwt') return null
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

export function setAccessToken(token: string | null) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token)
    else localStorage.removeItem(TOKEN_KEY)
  } catch {
    /* ignore */
  }
}

export function isJwtMode() {
  return effectiveAuthMode === 'jwt'
}

/**
 * Ziel-URL nach E-Mail-Bestätigung / Passwort-Reset (Supabase Auth).
 * Muss /app sein — nur dort läuft AuthProvider (nicht auf der Landing Page /).
 */
export function getAuthRedirectUrl(): string {
  const configured = (import.meta.env.VITE_APP_URL as string | undefined)?.trim().replace(/\/$/, '')
  if (typeof window !== 'undefined' && window.location?.origin) {
    const origin = window.location.origin
    if (!/^https?:\/\/127\.0\.0\.1(:\d+)?$/i.test(origin)) {
      return `${origin}/app`
    }
  }
  if (configured) return `${configured}/app`
  if (typeof window !== 'undefined' && window.location?.origin) {
    return `${window.location.origin}/app`
  }
  return 'http://localhost:5173/app'
}

/** Supabase Auth-Callback (?code=, #access_token, recovery) in der URL? */
export function hasAuthCallbackInUrl(): boolean {
  if (typeof window === 'undefined') return false
  const search = new URLSearchParams(window.location.search)
  const hash = new URLSearchParams(window.location.hash.replace(/^#/, ''))
  if (search.has('code') || search.has('error') || search.has('error_description')) return true
  if (hash.has('access_token') || hash.has('error') || hash.has('error_description')) return true
  const type = hash.get('type')
  return type === 'recovery' || type === 'signup' || type === 'magiclink'
}

/** Auth-Callback von Landing (/) nach /app weiterleiten — Query/Hash erhalten. */
export function appPathPreservingAuthCallback(): string {
  if (typeof window === 'undefined') return '/app'
  return `/app${window.location.search}${window.location.hash}`
}

/** Production oder explizit jwt — App erst nach Login/Registrierung. */
export function requiresAuthGate() {
  return isJwtMode() || import.meta.env.PROD
}

export function getActiveTenantSlug(): string {
  try {
    const stored = localStorage.getItem(TENANT_SLUG_KEY)
    if (stored?.trim()) return stored.trim()
  } catch {
    /* ignore */
  }
  // JWT resolves the user's memberships until an explicit workspace is selected.
  return isJwtMode() ? '' : DEFAULT_TENANT_SLUG
}

export function setActiveTenantSlug(slug: string) {
  try {
    localStorage.setItem(TENANT_SLUG_KEY, slug.trim())
  } catch {
    /* ignore */
  }
}

export function clearActiveTenantSlug() {
  try {
    localStorage.removeItem(TENANT_SLUG_KEY)
  } catch {
    /* ignore */
  }
}
