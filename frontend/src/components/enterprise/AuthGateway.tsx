import { useEffect, useMemo, useState } from 'react'
import {
  Building2, Check, Eye, EyeOff, Loader2, Lock, Mail, Sparkles,
  User, UserPlus,
} from 'lucide-react'
import Logo from '../Logo'
import LegalFooterLinks from '../LegalFooterLinks'
import { api } from '../../lib/api'
import { getAuthRedirectUrl, setAccessToken, setActiveTenantSlug } from '../../lib/auth'
import { getSupabase } from '../../lib/supabase'
import { notifyApiError } from '../../lib/notify'
import { ApiError, toast } from '../../lib/toast'
import { resetOnboarding } from '../../lib/onboarding'

export type AuthGatewayMode = 'login' | 'signup' | 'verify' | 'workspace'

type Props = {
  mode: AuthGatewayMode
  verifyEmail?: string
  onModeChange?: (mode: AuthGatewayMode) => void
  onPendingVerify?: (email: string) => void
  onAuthenticated?: () => void
  /** Workspace-Screen: anderes Konto / zur Anmeldung */
  onGoToLogin?: () => void
  workspaceCompanyName?: string
  workspaceDisplayName?: string
  initialError?: string | null
}

function AuthSubfooter({
  children,
  onAction,
  actionLabel,
}: {
  children?: React.ReactNode
  onAction: () => void
  actionLabel: string
}) {
  return (
    <p className="auth-gateway-footer">
      {children}
      <button type="button" className="auth-gateway-footer-link" onClick={onAction}>
        {actionLabel}
      </button>
    </p>
  )
}

function validatePassword(pw: string): string | null {
  if (pw.length < 8) return 'Mindestens 8 Zeichen'
  if (!/[a-zA-Z]/.test(pw)) return 'Mindestens ein Buchstabe'
  if (!/[0-9]/.test(pw)) return 'Mindestens eine Zahl'
  return null
}

/** Workspace existiert schon (409) oder Register antwortete 500 nach erfolgreichem Commit. */
async function recoverExistingWorkspace(err: unknown): Promise<boolean> {
  if (!(err instanceof ApiError) || ![409, 500].includes(err.status)) return false
  try {
    const boot = await api.getAuthBootstrap()
    if (!boot.needs_registration && boot.tenant?.slug) {
      setActiveTenantSlug(boot.tenant.slug)
      return true
    }
  } catch {
    /* bootstrap unavailable */
  }
  return false
}

function mapAuthError(err: unknown, fallback: string): string {
  const msg = err instanceof Error ? err.message : String(err)
  const lower = msg.toLowerCase()
  if (lower.includes('invalid login') || lower.includes('invalid_credentials')) {
    return 'E-Mail oder Passwort ist falsch.'
  }
  if (lower.includes('already registered') || lower.includes('already exists')) {
    return 'Diese E-Mail ist bereits registriert — bitte anmelden.'
  }
  if (lower.includes('password')) return 'Passwort erfüllt nicht die Anforderungen (min. 8 Zeichen).'
  if (lower.includes('rate limit') || lower.includes('rate_limit')) {
    return 'Zu viele Anfragen. Bitte warte etwas und versuche es erneut.'
  }
  return msg || fallback
}

export default function AuthGateway({
  mode,
  verifyEmail = '',
  onModeChange,
  onPendingVerify,
  onAuthenticated,
  onGoToLogin,
  workspaceCompanyName = '',
  workspaceDisplayName = '',
  initialError = null,
}: Props) {
  const [tab, setTab] = useState<'login' | 'signup'>(mode === 'signup' ? 'signup' : 'login')
  const [forgotOpen, setForgotOpen] = useState(false)
  const [forgotSent, setForgotSent] = useState(false)
  const [displayName, setDisplayName] = useState(workspaceDisplayName)
  const [companyName, setCompanyName] = useState(workspaceCompanyName)
  const [email, setEmail] = useState(verifyEmail || '')
  const [password, setPassword] = useState('')
  const [password2, setPassword2] = useState('')
  const [showPw, setShowPw] = useState(false)
  const [loading, setLoading] = useState(false)

  const pwHint = useMemo(() => validatePassword(password), [password])
  const pwMatch = !password2 || password === password2

  const checkoutPlanLabel = useMemo(() => {
    const slug = new URLSearchParams(window.location.search).get('plan')
    const labels: Record<string, string> = { starter: 'Starter', growth: 'Growth', agency: 'Agency' }
    return slug && labels[slug] ? labels[slug] : null
  }, [])

  useEffect(() => {
    if (mode === 'login' || mode === 'signup') setTab(mode)
  }, [mode])

  useEffect(() => {
    if (mode === 'workspace') {
      if (workspaceCompanyName) setCompanyName(workspaceCompanyName)
      if (workspaceDisplayName) setDisplayName(workspaceDisplayName)
    }
  }, [mode, workspaceCompanyName, workspaceDisplayName])

  const switchTab = (next: 'login' | 'signup') => {
    setForgotOpen(false)
    setForgotSent(false)
    setTab(next)
    onModeChange?.(next)
  }

  const goToLogin = () => {
    if (mode === 'workspace' && onGoToLogin) {
      onGoToLogin()
      return
    }
    switchTab('login')
    onModeChange?.('login')
  }

  const submitForgotPassword = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!email.trim()) {
      toast.error('Bitte deine E-Mail-Adresse eingeben')
      return
    }
    const sb = getSupabase()
    if (!sb) return
    setLoading(true)
    try {
      const { error } = await sb.auth.resetPasswordForEmail(email.trim(), {
        redirectTo: `${getAuthRedirectUrl()}?recovery=1`,
      })
      if (error) throw error
      setForgotSent(true)
      toast.success('Link zum Zurücksetzen wurde gesendet — bitte Postfach prüfen')
    } catch (err) {
      toast.error(mapAuthError(err, 'E-Mail konnte nicht gesendet werden'))
    } finally {
      setLoading(false)
    }
  }

  const finishWorkspace = async (e: React.FormEvent) => {
    e.preventDefault()
    if (companyName.trim().length < 2) {
      toast.error('Bitte mindestens zwei Zeichen für den Workspace-Namen eingeben')
      return
    }
    setLoading(true)
    try {
      const sb = getSupabase()
      const sess = (await sb?.auth.getSession())?.data.session
      if (sess?.access_token) setAccessToken(sess.access_token)
      const res = await api.registerWorkspace({
        company_name: companyName.trim(),
        display_name: displayName.trim() || undefined,
      })
      setActiveTenantSlug(res.tenant.slug)
      const uid = (await sb?.auth.getUser())?.data.user?.id
      resetOnboarding(uid)
      toast.success(res.message)
      onAuthenticated?.()
    } catch (err) {
      if (await recoverExistingWorkspace(err)) {
        const uid = (await getSupabase()?.auth.getUser())?.data.user?.id
        resetOnboarding(uid)
        toast.success('Workspace gefunden — weiter zur Zahlung.')
        onAuthenticated?.()
        return
      }
      notifyApiError(err, 'Workspace konnte nicht erstellt werden')
    } finally {
      setLoading(false)
    }
  }

  const submitLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    const sb = getSupabase()
    if (!sb) return
    setLoading(true)
    try {
      const { data, error } = await sb.auth.signInWithPassword({
        email: email.trim(),
        password,
      })
      if (error) throw error
      if (data.session?.access_token) setAccessToken(data.session.access_token)
      toast.success('Schön, dass du wieder da bist.')
      onAuthenticated?.()
    } catch (err) {
      toast.error(mapAuthError(err, 'Anmeldung fehlgeschlagen'))
    } finally {
      setLoading(false)
    }
  }

  const submitSignup = async (e: React.FormEvent) => {
    e.preventDefault()
    const pwErr = validatePassword(password)
    if (pwErr) {
      toast.error(pwErr)
      return
    }
    if (password !== password2) {
      toast.error('Passwörter stimmen nicht überein')
      return
    }
    if (companyName.trim().length < 2) {
      toast.error('Bitte mindestens zwei Zeichen für den Workspace-Namen eingeben')
      return
    }
    const sb = getSupabase()
    if (!sb) return
    setLoading(true)
    try {
      const { data, error } = await sb.auth.signUp({
        email: email.trim(),
        password,
        options: {
          emailRedirectTo: getAuthRedirectUrl(),
          data: {
            full_name: displayName.trim() || undefined,
            company_name: companyName.trim(),
          },
        },
      })
      if (error) throw error

      if (data.session) {
        setAccessToken(data.session.access_token)
        // AuthProvider owns workspace bootstrap; do not race a second registration.
        resetOnboarding(data.user?.id)
        toast.success('Konto steht — weiter zur Zahlung.')
        onAuthenticated?.()
        return
      }

      onPendingVerify?.(email.trim())
      onModeChange?.('verify')
      toast.success('Fast geschafft — bitte bestätige deine E-Mail')
    } catch (err) {
      toast.error(mapAuthError(err, 'Registrierung fehlgeschlagen'))
    } finally {
      setLoading(false)
    }
  }

  const resendVerification = async () => {
    const sb = getSupabase()
    if (!sb || !email.trim()) return
    setLoading(true)
    try {
      const { error } = await sb.auth.resend({
        type: 'signup',
        email: email.trim(),
        options: { emailRedirectTo: getAuthRedirectUrl() },
      })
      if (error) throw error
      toast.success('Bestätigungs-Mail wurde erneut gesendet')
    } catch (err) {
      toast.error(mapAuthError(err, 'E-Mail konnte nicht gesendet werden'))
    } finally {
      setLoading(false)
    }
  }

  if (mode === 'verify') {
    return (
      <div className="auth-gateway-page">
        <div className="auth-gateway-shell fancy-modal fancy-fade-in">
          <div className="auth-gateway-brand">
            <a href="/" aria-label="LeadFactory Startseite"><Logo size="md" showTagline={false} /></a>
          </div>
          <div className="auth-gateway-icon-ring">
            <Mail className="w-7 h-7 text-brand-300" />
          </div>
          <h1 className="auth-gateway-title">E-Mail bestätigen</h1>
          <p className="auth-gateway-sub">
            Wir haben einen Link an <strong className="text-slate-200">{email || 'deine Adresse'}</strong> gesendet.
            Nach dem Klick wirst du automatisch eingeloggt und richtest deinen Workspace ein.
          </p>
          <button
            type="button"
            className="btn-secondary w-full mt-6"
            disabled={loading}
            onClick={() => void resendVerification()}
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin mx-auto" /> : 'Link erneut senden'}
          </button>
          <button
            type="button"
            className="auth-gateway-link mt-4"
            onClick={() => onModeChange?.('login')}
          >
            Zurück zur Anmeldung
          </button>
        </div>
      </div>
    )
  }

  if (mode === 'workspace') {
    return (
      <div className="auth-gateway-page">
        <div className="auth-gateway-shell fancy-modal fancy-fade-in">
          <div className="auth-gateway-brand">
            <a href="/" aria-label="LeadFactory Startseite"><Logo size="md" showTagline={false} /></a>
          </div>
          <div className="auth-gateway-kicker">
            <Sparkles className="w-4 h-4" />
            Letzter Schritt
          </div>
          <h1 className="auth-gateway-title">Dein Workspace</h1>
          <p className="auth-gateway-sub">
            Ein Name für dein Team — danach startet deine Tour und der KI-Joystick auf Home.
          </p>

          <form onSubmit={finishWorkspace} className="space-y-4 mt-6">
            <label className="block">
              <span className="text-xs text-slate-500 mb-1 block">Firmen- / Workspace-Name</span>
              <div className="relative">
                <Building2 className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                <input
                  className="input pl-10"
                  required
                  value={companyName}
                  onChange={e => setCompanyName(e.target.value)}
                  placeholder="z. B. Malenbeck Handel"
                />
              </div>
            </label>
            <label className="block">
              <span className="text-xs text-slate-500 mb-1 block">Dein Name (optional)</span>
              <div className="relative">
                <User className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                <input
                  className="input pl-10"
                  value={displayName}
                  onChange={e => setDisplayName(e.target.value)}
                  placeholder="Vor- und Nachname"
                />
              </div>
            </label>
            <button type="submit" className="btn-primary w-full flex items-center justify-center gap-2" disabled={loading}>
              {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Check className="w-4 h-4" />}
              {loading ? 'Wird eingerichtet…' : 'Workspace erstellen & Tour starten'}
            </button>
          </form>
          <AuthSubfooter onAction={goToLogin} actionLabel="Anmelden">
            Bereits ein Konto?{' '}
          </AuthSubfooter>
        </div>
      </div>
    )
  }

  return (
    <div className="auth-gateway-page">
      <div className="auth-gateway-layout">
        <aside className="auth-gateway-hero fancy-fade-in">
          <div className="auth-gateway-hero-glow" aria-hidden />
          <a href="/" aria-label="LeadFactory Startseite" className="relative inline-flex"><Logo size="md" showTagline /></a>
          <h2 className="auth-gateway-hero-title">
            B2B Intelligence.
            <span className="auth-gateway-hero-accent"> Ein Workspace.</span>
          </h2>
          <p className="auth-gateway-hero-text">
            {checkoutPlanLabel
              ? `Plan ${checkoutPlanLabel} sichern — nach der Kontoanlage geht es direkt zur Zahlung (Stripe), ohne Testphase.`
              : 'Leads finden, Pipeline führen, Outreach senden — modern, klar, auf Deutsch. Mit Tour und KI-Joystick ab Minute eins.'}
          </p>
          <ul className="auth-gateway-hero-list">
            <li><Check className="w-4 h-4 text-brand-400" /> Discover &amp; Impressum in einem Flow</li>
            <li><Check className="w-4 h-4 text-brand-400" /> Sales Hub &amp; Outreach-Kampagnen</li>
            <li><Check className="w-4 h-4 text-brand-400" /> Geführte Playbooks statt Tool-Hopping</li>
          </ul>
        </aside>

        <div className="auth-gateway-shell fancy-modal fancy-fade-in">
          <a href="/" aria-label="LeadFactory Startseite" className="flex justify-center mb-6 lg:hidden"><Logo size="sm" showTagline={false} /></a>
          <div className="auth-gateway-tabs">
            <button
              type="button"
              className={`auth-gateway-tab ${tab === 'login' ? 'auth-gateway-tab--active' : ''}`}
              onClick={() => switchTab('login')}
            >
              Anmelden
            </button>
            <button
              type="button"
              className={`auth-gateway-tab ${tab === 'signup' ? 'auth-gateway-tab--active' : ''}`}
              onClick={() => switchTab('signup')}
            >
              <UserPlus className="w-4 h-4" />
              Registrieren
            </button>
          </div>

          <h1 className="auth-gateway-title">{tab === 'signup' ? 'Konto erstellen' : forgotOpen ? 'Passwort zurücksetzen' : 'Willkommen zurück'}</h1>
          {initialError && (
            <p className="mt-4 text-sm text-amber-200/90 text-center leading-relaxed px-2">
              {initialError}
            </p>
          )}

          {tab === 'login' ? (
            forgotOpen ? (
              <div className="mt-6 space-y-4">
                {forgotSent ? (
                  <>
                    <p className="text-sm text-slate-300 text-center leading-relaxed">
                      Falls ein Konto für <strong className="text-slate-100">{email}</strong> existiert,
                      haben wir dir einen Link zum Zurücksetzen des Passworts geschickt.
                    </p>
                    <p className="text-[11px] text-slate-500 text-center">
                      Spam-Ordner prüfen · Link ist ca. 1 Stunde gültig
                    </p>
                  </>
                ) : (
                  <>
                    <p className="text-sm text-slate-400">
                      Gib deine E-Mail ein — wir senden dir einen Link zum neuen Passwort.
                    </p>
                    <form onSubmit={submitForgotPassword} className="space-y-4">
                      <label className="block">
                        <span className="text-xs text-slate-500 mb-1 block">E-Mail</span>
                        <div className="relative">
                          <Mail className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                          <input
                            type="email"
                            className="input pl-10"
                            autoComplete="email"
                            required
                            value={email}
                            onChange={e => setEmail(e.target.value)}
                          />
                        </div>
                      </label>
                      <button
                        type="submit"
                        className="btn-primary w-full flex items-center justify-center gap-2"
                        disabled={loading}
                      >
                        {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
                        {loading ? 'Wird gesendet…' : 'Link senden'}
                      </button>
                    </form>
                  </>
                )}
                <button
                  type="button"
                  className="auth-gateway-footer-link w-full text-center"
                  onClick={() => {
                    setForgotOpen(false)
                    setForgotSent(false)
                  }}
                >
                  Zurück zur Anmeldung
                </button>
              </div>
            ) : (
              <form onSubmit={submitLogin} className="space-y-4 mt-6">
                <p className="text-sm text-slate-400">Melde dich an und spring zurück ins Control Center.</p>
                <label className="block">
                  <span className="text-xs text-slate-500 mb-1 block">E-Mail</span>
                  <div className="relative">
                    <Mail className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                    <input
                      type="email"
                      className="input pl-10"
                      autoComplete="email"
                      required
                      value={email}
                      onChange={e => setEmail(e.target.value)}
                    />
                  </div>
                </label>
                <div className="block">
                  <div className="flex items-center justify-between mb-1">
                    <label htmlFor="auth-login-password" className="text-xs text-slate-500">Passwort</label>
                    <button
                      type="button"
                      className="auth-gateway-forgot-link"
                      onClick={() => {
                        setForgotOpen(true)
                        setForgotSent(false)
                      }}
                    >
                      Passwort vergessen?
                    </button>
                  </div>
                  <div className="relative">
                    <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                    <input
                      id="auth-login-password"
                      type={showPw ? 'text' : 'password'}
                      className="input pl-10 pr-10"
                      autoComplete="current-password"
                      required
                      value={password}
                      onChange={e => setPassword(e.target.value)}
                    />
                    <button
                      type="button"
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-300"
                      onClick={() => setShowPw(v => !v)}
                      aria-label={showPw ? 'Passwort verbergen' : 'Passwort anzeigen'}
                    >
                      {showPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                    </button>
                  </div>
                </div>
                <button type="submit" className="btn-primary w-full flex items-center justify-center gap-2" disabled={loading}>
                  {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
                  {loading ? 'Anmelden…' : 'Anmelden'}
                </button>
              </form>
            )
          ) : (
            <form onSubmit={submitSignup} className="space-y-4 mt-6">
              <p className="text-sm text-slate-400">Konto kostenlos anlegen. Für den Workspace wählst du anschließend einen kostenpflichtigen Monatsplan.</p>
              <label className="block">
                <span className="text-xs text-slate-500 mb-1 block">Dein Name</span>
                <div className="relative">
                  <User className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                  <input
                    className="input pl-10"
                    autoComplete="name"
                    value={displayName}
                    onChange={e => setDisplayName(e.target.value)}
                    placeholder="Vor- und Nachname"
                  />
                </div>
              </label>
              <label className="block">
                <span className="text-xs text-slate-500 mb-1 block">Firmen- / Workspace-Name</span>
                <div className="relative">
                  <Building2 className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                  <input
                    className="input pl-10"
                    required
                    value={companyName}
                    onChange={e => setCompanyName(e.target.value)}
                    placeholder="z. B. Meine Firma GmbH"
                  />
                </div>
              </label>
              <label className="block">
                <span className="text-xs text-slate-500 mb-1 block">E-Mail</span>
                <div className="relative">
                  <Mail className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                  <input
                    type="email"
                    className="input pl-10"
                    autoComplete="email"
                    required
                    value={email}
                    onChange={e => setEmail(e.target.value)}
                  />
                </div>
              </label>
              <div className="block">
                <label htmlFor="auth-signup-password" className="text-xs text-slate-500 mb-1 block">Passwort</label>
                <div className="relative">
                  <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                  <input
                    id="auth-signup-password"
                    type={showPw ? 'text' : 'password'}
                    className="input pl-10 pr-10"
                    autoComplete="new-password"
                    required
                    value={password}
                    onChange={e => setPassword(e.target.value)}
                  />
                  <button
                    type="button"
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-300"
                    onClick={() => setShowPw(v => !v)}
                    aria-label={showPw ? 'Passwort verbergen' : 'Passwort anzeigen'}
                  >
                    {showPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
                {password && (
                  <p className={`text-[11px] mt-1 ${pwHint ? 'text-amber-400' : 'text-emerald-400/90'}`}>
                    {pwHint ?? 'Passwortstärke: gut'}
                  </p>
                )}
              </div>
              <label className="block">
                <span className="text-xs text-slate-500 mb-1 block">Passwort wiederholen</span>
                <div className="relative">
                  <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                  <input
                    type={showPw ? 'text' : 'password'}
                    className="input pl-10"
                    autoComplete="new-password"
                    required
                    value={password2}
                    onChange={e => setPassword2(e.target.value)}
                  />
                </div>
                {password2 && !pwMatch && (
                  <p className="text-[11px] mt-1 text-red-400">Passwörter stimmen nicht überein</p>
                )}
              </label>
              <button type="submit" className="btn-primary w-full flex items-center justify-center gap-2" disabled={loading}>
                {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
                {loading
                  ? 'Konto wird erstellt…'
                  : checkoutPlanLabel
                    ? `Weiter zur Zahlung · ${checkoutPlanLabel}`
                    : 'Konto anlegen'}
              </button>
              <p className="text-[11px] text-slate-600 text-center leading-relaxed">
                Informationen zur Nutzung und zur Verarbeitung deiner Daten findest du in unseren Nutzungsbedingungen und Datenschutzhinweisen.
              </p>
              <LegalFooterLinks />
              <AuthSubfooter onAction={goToLogin} actionLabel="Anmelden">
                Bereits ein Konto?{' '}
              </AuthSubfooter>
            </form>
          )}
        </div>
      </div>
    </div>
  )
}
