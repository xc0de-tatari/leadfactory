import { useEffect, useState } from 'react'
import { apiFetchUrl } from '../lib/api'
import { getActiveTenantSlug, setAccessToken } from '../lib/auth'
import { getSupabase } from '../lib/supabase'

type ImportResult = { group_id: number | null; imported: number; duplicates: number; already_imported: boolean }

export default function PurchaseWorkspaceImport({ token }: { token: string }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<ImportResult | null>(null)
  const [signedIn, setSignedIn] = useState(false)
  const [checkingSession, setCheckingSession] = useState(true)
  useEffect(() => {
    let cancelled = false
    const sb = getSupabase()
    if (!sb) { setCheckingSession(false); return }
    void sb.auth.getSession().then(({ data, error: authError }) => {
      if (!cancelled) {
        const token = authError ? null : data.session?.access_token ?? null
        setAccessToken(token)
        setSignedIn(!!token)
      }
    }).catch(() => {
      if (!cancelled) setSignedIn(false)
    }).finally(() => { if (!cancelled) setCheckingSession(false) })
    const { data: subscription } = sb.auth.onAuthStateChange((_event, session) => {
      if (!cancelled) {
        setAccessToken(session?.access_token ?? null)
        setSignedIn(!!session)
      }
    })
    return () => { cancelled = true; subscription.subscription.unsubscribe() }
  }, [])
  const workspace = getActiveTenantSlug()
  const returnTo = `/datenbank/erfolg?t=${encodeURIComponent(token)}`
  async function importPurchase() {
    setBusy(true)
    setError('')
    try {
      const sb = getSupabase()
      const current = await sb?.auth.getSession()
      const sessionToken = current?.error ? null : current?.data.session?.access_token
      if (!sessionToken) {
        setAccessToken(null)
        setSignedIn(false)
        throw new Error('Deine Sitzung ist abgelaufen. Bitte melde dich erneut an.')
      }
      setAccessToken(sessionToken)
      const headers: Record<string, string> = { Authorization: `Bearer ${sessionToken}` }
      const slug = getActiveTenantSlug()
      if (slug) headers['X-Tenant-Slug'] = slug
      const response = await fetch(apiFetchUrl(`/api/shop/orders/${encodeURIComponent(token)}/workspace-import`), { method: 'POST', headers })
      const body = await response.json().catch(() => ({}))
      if (!response.ok) {
        if (response.status === 401) {
          await sb?.auth.signOut({ scope: 'local' }).catch(() => {})
          setAccessToken(null)
          setSignedIn(false)
          throw new Error('Deine Sitzung ist abgelaufen. Bitte melde dich erneut an.')
        }
        throw new Error(typeof body.message === 'string' ? body.message
          : typeof body.detail === 'string' ? body.detail : 'Import fehlgeschlagen. Bitte erneut versuchen.')
      }
      setResult(body)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Import fehlgeschlagen.')
    } finally { setBusy(false) }
  }
  return <section className="mt-8 border-t border-slate-700 pt-6 text-left">
    <h2 className="text-lg font-semibold text-white">Im Workspace verwenden</h2>
    <p className="text-sm text-slate-400 mt-2">Übernimm diesen Kauf einmalig in deinen Workspace. Vorhandene Kontakte werden erkannt. Der Kauf erteilt keine Einwilligung für Werbe-E-Mails.</p>
    {result ? <div role="status" className="mt-4 text-sm text-emerald-400">
      {result.already_imported ? 'Dieser Kauf wurde bereits übernommen.' : `${result.imported} Kontakte hinzugefügt, ${result.duplicates} vorhandene Kontakte erkannt.`}
      <a href="/app" className="block mt-2 underline">Workspace öffnen</a>
    </div> : checkingSession ? <p className="text-sm text-slate-400 mt-3">Anmeldung wird geprüft…</p> : signedIn ? <>
      <p className="text-xs text-slate-400 mt-3">Ziel: {workspace || 'Dein Standard-Workspace'}. Die Zuordnung zu diesem Workspace ist dauerhaft.</p>
      <button type="button" disabled={busy} onClick={() => void importPurchase()} className="btn-secondary mt-4">{busy ? 'Kontakte werden übernommen…' : 'In diesen Workspace übernehmen'}</button>
    </> : <>
      <p className="text-xs text-slate-400 mt-3">Melde dich mit derselben bestätigten E-Mail-Adresse an, die du beim Kauf verwendet hast.</p>
      <a href={`/app?returnTo=${encodeURIComponent(returnTo)}`} className="btn-secondary inline-flex mt-4">Anmelden oder Konto erstellen</a>
    </>}
    {error && <p role="alert" className="text-sm text-red-400 mt-3">{error}</p>}
  </section>
}
