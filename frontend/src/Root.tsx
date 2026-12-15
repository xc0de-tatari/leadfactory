import { lazy, Suspense, useEffect } from 'react'
import LandingPage from './pages/LandingPage'
import CancellationPage from './pages/CancellationPage'
import DatabaseShopSuccessPage from './pages/DatabaseShopSuccessPage'
import DatabaseCatalogPage from './pages/DatabaseCatalogPage'
import LegalDocumentPage from './pages/LegalDocumentPage'
import SeoPageLoader from './pages/SeoPageLoader'
import WissenOverviewPage from './pages/WissenOverviewPage'
import WissenCategoryPage from './pages/WissenCategoryPage'
import AuthProvider from './components/enterprise/AuthProvider'
import { appPathPreservingAuthCallback, hasAuthCallbackInUrl } from './lib/auth'
import ToastProvider from './components/enterprise/ToastProvider'
import { LEGAL_DOCUMENTS, type LegalDocument } from './legal/legalContent'
import { getSeoSlugFromPath } from './seo/seoPages'
import { getWissenRoute, isLegacyThemenRoute } from './seo/hubs'

const App = lazy(() => import('./App'))

function LegacyRedirect({ to }: { to: string }) {
  useEffect(() => {
    window.location.replace(to)
  }, [to])
  return null
}

/** Passwort-Reset / Magic-Link landet oft auf / — Auth läuft nur unter /app. */
function AuthCallbackRedirect() {
  useEffect(() => {
    window.location.replace(appPathPreservingAuthCallback())
  }, [])
  return (
    <div className="min-h-screen flex flex-col items-center justify-center bg-slate-950 text-slate-400 gap-3">
      <div className="w-8 h-8 rounded-full border-2 border-brand-500/40 border-t-brand-400 animate-spin" />
      <p className="text-sm">Anmeldung wird vorbereitet…</p>
    </div>
  )
}

function isDatabaseShopSuccessRoute(): boolean {
  const path = window.location.pathname.replace(/\/$/, '')
  return path === '/datenbank/erfolg'
}

function isAppRoute(): boolean {
  const path = window.location.pathname
  return path === '/app' || path.startsWith('/app/')
}

function legalDocument(): LegalDocument | null {
  const slug = window.location.pathname.replace(/\/$/, '').slice(1)
  if (slug === 'impressum' || slug === 'datenschutz' || slug === 'agb') {
    return LEGAL_DOCUMENTS[slug]
  }
  return null
}

export default function Root() {
  if (window.location.pathname.replace(/\/$/, '') === '/kuendigen') return <CancellationPage />
  if (!isAppRoute() && hasAuthCallbackInUrl()) return <AuthCallbackRedirect />
  if (window.location.pathname.replace(/\/$/, '') === '/datenbanken') return <DatabaseCatalogPage />
  const legal = legalDocument()
  if (legal) {
    return (
      <>
        <ToastProvider />
        <LegalDocumentPage doc={legal} />
      </>
    )
  }

  if (isDatabaseShopSuccessRoute()) {
    return (
      <>
        <ToastProvider />
        <DatabaseShopSuccessPage />
      </>
    )
  }

  if (isLegacyThemenRoute(window.location.pathname)) {
    return <LegacyRedirect to="/wissen" />
  }

  const wissenRoute = getWissenRoute(window.location.pathname)
  if (wissenRoute === 'overview') {
    return (
      <>
        <ToastProvider />
        <WissenOverviewPage />
      </>
    )
  }
  if (wissenRoute) {
    return (
      <>
        <ToastProvider />
        <WissenCategoryPage category={wissenRoute} />
      </>
    )
  }

  const seoSlug = getSeoSlugFromPath(window.location.pathname)
  if (seoSlug) {
    return (
      <>
        <ToastProvider />
        <SeoPageLoader slug={seoSlug} />
      </>
    )
  }

  if (isAppRoute()) {
    return (
      <>
        <ToastProvider />
        <AuthProvider>
          <Suspense fallback={<main className="min-h-screen flex items-center justify-center bg-slate-950 text-slate-300" role="status">Dein Workspace wird geladen…</main>}><App /></Suspense>
        </AuthProvider>
      </>
    )
  }

  if (window.location.pathname !== '/') {
    return <main className="min-h-screen flex flex-col items-center justify-center gap-6 px-6 text-center bg-slate-950 text-slate-200">
      <p className="text-brand-400 text-sm">LeadFactory · 404</p>
      <h1 className="text-3xl font-semibold">Diese Seite gibt es nicht</h1>
      <p className="text-slate-400">Prüfe den Link oder öffne den Datenkatalog.</p>
      <div className="flex flex-wrap gap-4"><a href="/" className="btn-secondary">Zur Startseite</a><a href="/datenbanken" className="btn-primary">Datenkatalog</a></div>
    </main>
  }

  return (
    <>
      <ToastProvider />
      <LandingPage />
    </>
  )
}
