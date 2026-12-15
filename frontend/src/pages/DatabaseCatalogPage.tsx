import { useEffect } from 'react'
import Logo from '../components/Logo'
import LandingDatabaseShop from '../components/landing/LandingDatabaseShop'

export default function DatabaseCatalogPage() {
  useEffect(() => {
    document.documentElement.classList.add('lp-page')
    const previous = document.title
    document.title = 'Datenkatalog · LeadFactory'
    return () => { document.documentElement.classList.remove('lp-page'); document.title = previous }
  }, [])
  return <div className="lp-root min-h-screen">
    <header className="border-b border-slate-800"><div className="lp-container flex flex-wrap items-center justify-between py-5 gap-4">
      <a href="/" aria-label="LeadFactory Startseite"><Logo showTagline={false} size="sm" /></a>
      <nav className="flex items-center gap-6 text-sm" aria-label="Hauptnavigation"><a href="/datenbanken" aria-current="page" className="text-brand-400">Datenkatalog</a><a href="/app" className="text-slate-300">Mein Workspace</a></nav>
    </div></header>
    <main><LandingDatabaseShop /></main>
    <footer className="lp-container flex flex-wrap gap-6 py-8 text-xs text-slate-400"><a href="/impressum">Impressum & Kontakt</a><a href="/datenschutz">Datenschutz</a><a href="/agb">Nutzungsbedingungen</a></footer>
  </div>
}
