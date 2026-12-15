import { Component, type ReactNode } from 'react'
import Logo from './Logo'

/** Keep navigation available after a rendering or lazy chunk failure. */
export default class AppErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() { return { failed: true } }

  render() {
    if (!this.state.failed) return this.props.children
    return <main className="min-h-screen bg-slate-950 text-slate-200 flex flex-col justify-center items-center gap-6 p-6 text-center" role="alert">
      <a href="/" aria-label="LeadFactory Startseite"><Logo showTagline={false} /></a>
      <h1 className="text-2xl font-semibold">Die Ansicht konnte nicht geladen werden</h1>
      <p className="text-slate-400 max-w-lg">Bitte lade die Seite erneut. Falls du gerade bezahlt hast, bestelle nicht noch einmal, sondern prüfe zuerst deinen Bestelllink oder deinen Workspace.</p>
      <div className="flex flex-wrap justify-center gap-3">
        <button type="button" className="btn-primary" onClick={() => window.location.reload()}>Seite neu laden</button>
        <a href="/" className="btn-secondary">Zur Startseite</a>
      </div>
    </main>
  }
}
