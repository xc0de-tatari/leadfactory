import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import type { Session, User } from '@supabase/supabase-js'
import { api, isTransientConnectionError, type AuthMeResponse } from '../../lib/api'
import {
  clearActiveTenantSlug,
  applyServerAuthMode,
  requiresAuthGate,
  setAccessToken,
  setActiveTenantSlug,
} from '../../lib/auth'
import {
  establishSessionFromRedirect,
  isPasswordRecovery,
  setPasswordRecovery,
  metadataCompanyName,
  metadataDisplayName,
} from '../../lib/authSession'
import { getSupabase } from '../../lib/supabase'
import { ApiError } from '../../lib/toast'
import AuthGateway, { type AuthGatewayMode } from './AuthGateway'
import BillingPaywall from '../BillingPaywall'
import PasswordRecovery from './PasswordRecovery'
import Logo from '../Logo'

type AuthState = {
  loading: boolean
  session: Session | null
  user: User | null
  me: AuthMeResponse | null
  signOut: () => Promise<void>
  refreshMe: () => Promise<void>
}

const AuthContext = createContext<AuthState | null>(null)

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth nur innerhalb AuthProvider')
  return ctx
}

export function useAuthOptional() {
  return useContext(AuthContext)
}

function bootstrapErrorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    if (isTransientConnectionError(err)) {
      return 'Der Dienst ist vorübergehend nicht erreichbar. Bitte erneut versuchen. Deine Anmeldung bleibt erhalten.'
    }
    if (err.status === 401) {
      return (
        'Deine Sitzung ist abgelaufen. Bitte melde dich erneut an.'
      )
    }
    if (err.status === 403) {
      return 'Kein Zugriff auf diesen Workspace — abmelden, neu anmelden, oder Workspace neu anlegen.'
    }
    if (err.status === 503) {
      return (
        'Die Anmeldung ist vorübergehend nicht verfügbar. Bitte versuche es später erneut.'
      )
    }
    if (err.status === 500) {
      return (
        'Dein Workspace konnte gerade nicht geladen werden. Bitte versuche es erneut.'
      )
    }
    return err.message || 'Anmeldung konnte nicht abgeschlossen werden.'
  }
  const raw = err instanceof Error ? err.message : String(err)
  if (/failed to fetch|network|load failed|502|503|504|ECONNREFUSED/i.test(raw)) {
    return 'Der Dienst ist vorübergehend nicht erreichbar. Bitte erneut versuchen. Deine Anmeldung bleibt erhalten.'
  }
  return raw || 'Anmeldung konnte nicht abgeschlossen werden.'
}

export default function AuthProvider({ children }: { children: ReactNode }) {
  const [authGateResolved, setAuthGateResolved] = useState(false)
  const [requiresJwt, setRequiresJwt] = useState(requiresAuthGate())
  const [loading, setLoading] = useState(requiresAuthGate())
  const [bootstrapping, setBootstrapping] = useState(false)
  const [session, setSession] = useState<Session | null>(null)
  const [me, setMe] = useState<AuthMeResponse | null>(null)
  const [authReady, setAuthReady] = useState(false)
  const [gatewayMode, setGatewayMode] = useState<AuthGatewayMode>(() => {
    if (typeof window === 'undefined') return 'login'
    const params = new URLSearchParams(window.location.search)
    const plan = params.get('plan')
    const planCheckout = plan && ['starter', 'growth', 'agency'].includes(plan)
    return params.get('signup') === '1' || planCheckout ? 'signup' : 'login'
  })
  const [pendingVerifyEmail, setPendingVerifyEmail] = useState('')
  const [bootstrapError, setBootstrapError] = useState<string | null>(null)
  const [workspacePrefill, setWorkspacePrefill] = useState({ company: '', display: '' })
  const [billingActive, setBillingActive] = useState<boolean | null>(null)
  const [recoveringPassword, setRecoveringPassword] = useState(isPasswordRecovery)
  const recoveryRef = useRef(recoveringPassword)
  const bootstrapBusyRef = useRef(false)
  const lastBootstrapTokenRef = useRef<string | null>(null)

  useEffect(() => {
    const key = 'leadfactory.purchaseReturn'
    const candidate = new URLSearchParams(window.location.search).get('returnTo')
    const safe = (value: string | null) => {
      if (!value) return null
      try {
        const url = new URL(value, window.location.origin)
        return url.origin === window.location.origin && url.pathname === '/datenbank/erfolg' && url.searchParams.has('t')
          ? `${url.pathname}${url.search}` : null
      } catch { return null }
    }
    try {
      const target = safe(candidate) || safe(sessionStorage.getItem(key))
      if (target) {
        sessionStorage.setItem(key, target)
        if (authReady && session && !recoveryRef.current) { sessionStorage.removeItem(key); window.location.replace(target) }
      }
    } catch { /* Login remains usable if storage is unavailable. */ }
  }, [authReady, session])

  useEffect(() => {
    let cancelled = false
    api
      .getAuthConfig()
      .then(cfg => {
        if (cancelled) return
        applyServerAuthMode(cfg.auth_mode)
        setRequiresJwt(cfg.auth_mode === 'jwt' || requiresAuthGate())
      })
      .catch(() => {
        if (!cancelled) setRequiresJwt(requiresAuthGate())
      })
      .finally(() => {
        if (!cancelled) setAuthGateResolved(true)
      })
    return () => {
      cancelled = true
    }
  }, [])

  const refreshMe = useCallback(async () => {
    try {
      const profile = await api.getAuthMe()
      setMe(profile)
    } catch (error) {
      setMe(null)
      throw error
    }
  }, [])

  // Header authentication is a development path, but descendants still require
  // the real AuthContext. Load identity from the backend; never fabricate roles.
  useEffect(() => {
    if (!import.meta.env.DEV || !authGateResolved || requiresJwt) return
    let cancelled = false
    api.getAuthMe().then(profile => {
      if (cancelled) return
      if (profile.auth_mode === 'jwt') {
        applyServerAuthMode('jwt')
        setRequiresJwt(true)
        return
      }
      setMe(profile)
    }).catch(() => { if (!cancelled) setMe(null) })
    return () => { cancelled = true }
  }, [authGateResolved, requiresJwt])

  const completeRegistration = useCallback(
    async (company: string, display?: string) => {
      const res = await api.registerWorkspace({
        company_name: company,
        display_name: display || undefined,
      })
      setActiveTenantSlug(res.tenant.slug)
      await refreshMe()
      setAuthReady(true)
      setBootstrapError(null)
      setGatewayMode('login')
    },
    [refreshMe],
  )

  const runBootstrap = useCallback(
    async (activeSession: Session) => {
      const token = activeSession.access_token
      if (!token || recoveryRef.current) return
      if (bootstrapBusyRef.current) return
      if (lastBootstrapTokenRef.current === token) return

      setAccessToken(token)
      bootstrapBusyRef.current = true
      setBootstrapping(true)
      setBootstrapError(null)
      try {
        const boot = await api.getAuthBootstrap()

        if (boot.needs_registration) {
          const company = metadataCompanyName(activeSession)
          const display = metadataDisplayName(activeSession)
          if (company.length >= 2) {
            try {
              await completeRegistration(company, display || undefined)
              lastBootstrapTokenRef.current = token
              return
            } catch (regErr) {
              const canRecover =
                regErr instanceof ApiError && [409, 500].includes(regErr.status)
              if (canRecover) {
                try {
                  const boot2 = await api.getAuthBootstrap()
                  if (!boot2.needs_registration && boot2.tenant?.slug) {
                    setActiveTenantSlug(boot2.tenant.slug)
                    await refreshMe()
                    setAuthReady(true)
                    lastBootstrapTokenRef.current = token
                    return
                  }
                } catch {
                  /* fall through to workspace form */
                }
              }
              setWorkspacePrefill({ company, display })
            }
          } else {
            setWorkspacePrefill({ company, display })
          }
          setGatewayMode('workspace')
          setMe(null)
          setAuthReady(false)
          return
        }

        if (boot.tenant?.slug) {
          setActiveTenantSlug(boot.tenant.slug)
        }
        await refreshMe()
        setAuthReady(true)
        lastBootstrapTokenRef.current = token
      } catch (err) {
        if (isTransientConnectionError(err)) {
          setBootstrapError(bootstrapErrorMessage(err))
          setAuthReady(false)
          return
        }
        lastBootstrapTokenRef.current = null
        setMe(null)
        setAuthReady(false)
        // A workspace/backend error must not destroy an otherwise valid session.
        // Keep retry and explicit sign-out available to the user.
        setBootstrapError(bootstrapErrorMessage(err))
        setGatewayMode('login')
      } finally {
        setBootstrapping(false)
        bootstrapBusyRef.current = false
      }
    },
    [completeRegistration, refreshMe],
  )

  useEffect(() => {
    if (!authGateResolved || !requiresJwt) {
      if (authGateResolved && !requiresJwt) setLoading(false)
      return
    }
    const sb = getSupabase()
    if (!sb) {
      setLoading(false)
      return
    }

    let cancelled = false

    const applySession = (s: Session | null) => {
      if (cancelled) return
      setSession(s)
      setAccessToken(s?.access_token ?? null)
    }

    if (recoveryRef.current) setPasswordRecovery(true)
    void (async () => {
      const { session: recovered, oauthError } = await establishSessionFromRedirect(sb)
      if (cancelled) return
      if (oauthError) {
        recoveryRef.current = false
        setRecoveringPassword(false)
        setPasswordRecovery(false)
        setBootstrapError(oauthError)
        setGatewayMode('login')
        setLoading(false)
        return
      }
      applySession(recovered)
      if (recovered?.access_token) {
        void runBootstrap(recovered)
      }
      setLoading(false)
    })().catch(() => {
      if (!cancelled) {
        setBootstrapError('Anmeldung konnte nicht abgeschlossen werden. Bitte fordere einen neuen Link an oder melde dich erneut an.')
        setLoading(false)
      }
    })

    const { data: sub } = sb.auth.onAuthStateChange((event, s) => {
      if (cancelled) return
      applySession(s)
      if (event === 'PASSWORD_RECOVERY' && s) {
        recoveryRef.current = true
        setRecoveringPassword(true)
        setPasswordRecovery(true)
        setAuthReady(false)
        setLoading(false)
        return
      }
      if (!s) {
        lastBootstrapTokenRef.current = null
        setMe(null)
        setAuthReady(false)
        clearActiveTenantSlug()
        // INITIAL_SESSION(null) is normal for a new visitor. Preserve ?signup=1,
        // plan checkout intent, and any callback error already shown.
        if (event === 'SIGNED_OUT') {
          setGatewayMode('login')
          setBootstrapError(null)
        }
        return
      }
      if (event === 'TOKEN_REFRESHED' || event === 'USER_UPDATED') {
        if (s.access_token) setAccessToken(s.access_token)
        return
      }
      if (event !== 'INITIAL_SESSION' && event !== 'SIGNED_IN') return
      if (!s.access_token || lastBootstrapTokenRef.current === s.access_token) return
      // Leave the Supabase auth callback before making further auth API calls.
      window.setTimeout(() => { if (!cancelled) void runBootstrap(s) }, 0)
    })

    return () => {
      cancelled = true
      sub.subscription.unsubscribe()
    }
  }, [authGateResolved, requiresJwt, runBootstrap])

  const signOut = useCallback(async () => {
    recoveryRef.current = false
    setRecoveringPassword(false)
    setPasswordRecovery(false)
    const sb = getSupabase()
    if (sb) await sb.auth.signOut({ scope: 'local' })
    setAccessToken(null)
    setSession(null)
    setMe(null)
    setAuthReady(false)
    clearActiveTenantSlug()
    setGatewayMode('login')
    setBootstrapError(null)
    lastBootstrapTokenRef.current = null
  }, [])

  const onAuthenticated = useCallback(async () => {
    const sb = getSupabase()
    if (!sb) return
    const { data } = await sb.auth.getSession()
    const s = data.session
    if (!s?.access_token) return
    setSession(s)
    setAccessToken(s.access_token)
    lastBootstrapTokenRef.current = null
    void runBootstrap(s)
  }, [runBootstrap])

  const value = useMemo<AuthState>(
    () => ({
      loading: loading || bootstrapping,
      session,
      user: session?.user ?? null,
      me,
      signOut,
      refreshMe,
    }),
    [loading, bootstrapping, session, me, signOut, refreshMe],
  )

  useEffect(() => {
    if (!authReady || !requiresJwt) {
      setBillingActive(requiresJwt ? null : true)
      return
    }
    let cancelled = false
    const fallback = window.setTimeout(() => {
      if (!cancelled) setBillingActive(prev => (prev === null ? false : prev))
    }, 12_000)
    api
      .getBillingUsage()
      .then(u => {
        if (!cancelled) setBillingActive(u.billing_active)
      })
      .catch(() => {
        if (!cancelled) setBillingActive(false)
      })
    return () => {
      cancelled = true
      window.clearTimeout(fallback)
    }
  }, [authReady, requiresJwt, me?.user_id])

  if (!authGateResolved) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center bg-slate-950 text-slate-400 gap-3">
        <div className="w-8 h-8 rounded-full border-2 border-brand-500/40 border-t-brand-400 animate-spin" />
        <p className="text-sm">LeadFactory wird geladen…</p>
      </div>
    )
  }

  if (import.meta.env.DEV && !requiresJwt) {
    return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
  }

  if (loading) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center bg-slate-950 text-slate-400 gap-3">
        <div className="w-8 h-8 rounded-full border-2 border-brand-500/40 border-t-brand-400 animate-spin" />
        <p className="text-sm">LeadFactory wird geladen…</p>
      </div>
    )
  }

  if (!getSupabase()) {
    return (
      <div className="auth-gateway-page">
        <div className="auth-gateway-shell fancy-modal text-center">
          <div className="auth-gateway-brand"><Logo size="md" showTagline={false} /></div>
          <h1 className="auth-gateway-title">Anmeldung gerade nicht verfügbar</h1>
          <p className="auth-gateway-sub">Bitte versuche es in Kürze erneut. Du kannst weiterhin unseren Datenbank-Shop besuchen.</p>
          <button type="button" className="btn-primary w-full mt-6" onClick={() => window.location.reload()}>Erneut versuchen</button>
          <a href="/" className="btn-secondary inline-flex justify-center w-full mt-3">Zur Startseite</a>
        </div>
      </div>
    )
  }

  if (!session) {
    return (
      <AuthGateway
        mode={gatewayMode === 'workspace' ? 'login' : gatewayMode}
        verifyEmail={pendingVerifyEmail}
        onPendingVerify={setPendingVerifyEmail}
        onModeChange={setGatewayMode}
        onAuthenticated={onAuthenticated}
        initialError={bootstrapError}
      />
    )
  }

  if (recoveringPassword) {
    return <PasswordRecovery
      onComplete={() => {
        recoveryRef.current = false
        setRecoveringPassword(false)
        setPasswordRecovery(false)
        lastBootstrapTokenRef.current = null
        void runBootstrap(session)
      }}
      onCancel={() => void signOut()}
    />
  }

  if (bootstrapping) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center bg-slate-950 text-slate-400 gap-3">
        <div className="w-8 h-8 rounded-full border-2 border-brand-500/40 border-t-brand-400 animate-spin" />
        <p className="text-sm">Workspace wird vorbereitet…</p>
      </div>
    )
  }

  if (bootstrapError && session) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-950 p-6">
        <div className="fancy-modal max-w-md p-8 text-center space-y-4">
          <p className="text-sm text-amber-200/90 leading-relaxed">{bootstrapError}</p>
          <button
            type="button"
            className="btn-primary w-full"
            onClick={() => {
              lastBootstrapTokenRef.current = null
              void runBootstrap(session)
            }}
          >
            Erneut versuchen
          </button>
          <button type="button" className="btn-secondary w-full text-sm" onClick={() => void signOut()}>
            Abmelden
          </button>
        </div>
      </div>
    )
  }

  if (!authReady) {
    return (
      <AuthGateway
        mode="workspace"
        verifyEmail={pendingVerifyEmail}
        onPendingVerify={setPendingVerifyEmail}
        onAuthenticated={onAuthenticated}
        onGoToLogin={() => void signOut()}
        workspaceCompanyName={workspacePrefill.company}
        workspaceDisplayName={workspacePrefill.display}
      />
    )
  }

  if (billingActive === null) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center bg-slate-950 text-slate-400 gap-3">
        <div className="w-8 h-8 rounded-full border-2 border-brand-500/40 border-t-brand-400 animate-spin" />
        <p className="text-sm">Konto wird geprüft…</p>
      </div>
    )
  }

  if (!billingActive) {
    const pendingPlan = new URLSearchParams(window.location.search).get('plan')
    const initialPlanSlug =
      pendingPlan && ['starter', 'growth', 'agency'].includes(pendingPlan) ? pendingPlan : null
    return (
      <BillingPaywall
        onActivated={() => setBillingActive(true)}
        initialPlanSlug={initialPlanSlug}
      />
    )
  }

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
