import { useEffect, useState } from 'react'
import { request } from '../../lib/api'

type Permission = { status: string; evidence_reference: string; granted_at: string | null; recorded_at?: string; recorded_by?: string }
type Result = { permission: Permission | null; eligible: boolean; blocked_reason: string | null }

export default function EmailPermissionEditor({ leadId, email }: { leadId: number; email: string }) {
  const [result, setResult] = useState<Result | null>(null)
  const [reference, setReference] = useState('')
  const [grantedAt, setGrantedAt] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  useEffect(() => {
    let active = true
    setResult(null); setReference(''); setGrantedAt(''); setConfirmed(false); setMessage('')
    request<Result>(`/api/email-permissions/${leadId}`).then(data => {
      if (active) setResult(data)
    }).catch(error => { if (active) setMessage(error instanceof Error ? error.message : 'Nachweis konnte nicht geladen werden') })
    return () => { active = false }
  }, [leadId, email])
  async function save(status: 'granted' | 'revoked') {
    setBusy(true); setMessage('')
    try {
      await request(`/api/email-permissions/${leadId}`, {
        method: 'PUT', body: JSON.stringify({ status, evidence_reference: reference.trim(), confirmed,
          granted_at: status === 'granted' ? new Date(grantedAt).toISOString() : null }),
      })
      setResult(await request<Result>(`/api/email-permissions/${leadId}`))
      setConfirmed(false)
      setMessage(status === 'granted' ? 'Nachweis dokumentiert. Bestehende Sperren werden dadurch nicht aufgehoben.' : 'Widerruf gespeichert. Wartende Marketing-E-Mails wurden abgebrochen.')
    } catch (error) { setMessage(error instanceof Error ? error.message : 'Speichern fehlgeschlagen') }
    finally { setBusy(false) }
  }
  return <section className="rounded-2xl border border-slate-200 p-4 space-y-3">
    <h3 className="font-semibold text-slate-900">E-Mail-Marketing: Einwilligungsnachweis</h3>
    <p className="text-sm text-slate-600">Für {email || 'diesen Kontakt fehlt eine E-Mail-Adresse'}. Ein Datenkauf oder eine öffentlich auffindbare Adresse enthält keine Werbeeinwilligung. Dokumentieren Sie einen tatsächlich vorhandenen Nachweis.</p>
    {result && <p className={`text-sm ${result.eligible ? 'text-emerald-700' : 'text-amber-800'}`}>{result.eligible ? 'Nachweis hinterlegt; aktuelle Empfängerprüfung bestanden.' : result.blocked_reason}</p>}
    {result?.permission && <p className="text-xs text-slate-500">Letzter Eintrag: {result.permission.status === 'granted' ? 'Einwilligung dokumentiert' : 'Widerrufen'} · {result.permission.evidence_reference}{result.permission.recorded_at ? ` · ${new Date(result.permission.recorded_at).toLocaleString('de-DE')}` : ''}</p>}
    <label className="block text-sm">Nachweisreferenz / Widerrufsgrund<input className="mt-1 w-full rounded-lg border p-2" value={reference} onChange={e => setReference(e.target.value)} placeholder="z. B. Referenz auf vorhandenen Double-Opt-in-Nachweis" maxLength={1000} /></label>
    <label className="block text-sm">Zeitpunkt der Einwilligung (Ihre lokale Zeit)<input type="datetime-local" className="mt-1 w-full rounded-lg border p-2" value={grantedAt} onChange={e => setGrantedAt(e.target.value)} /></label>
    <label className="flex gap-2 text-sm"><input type="checkbox" checked={confirmed} onChange={e => setConfirmed(e.target.checked)} />Ich bestätige, dass der dokumentierte Nachweis bzw. Widerruf für diese Adresse und dieses Unternehmen tatsächlich vorliegt.</label>
    <div className="flex gap-2 flex-wrap">
      <button type="button" className="rounded-lg bg-slate-900 px-3 py-2 text-white text-sm disabled:opacity-40" disabled={busy || !email || !confirmed || reference.trim().length < 3 || !grantedAt} onClick={() => save('granted')}>Einwilligung dokumentieren</button>
      <button type="button" className="rounded-lg border border-red-200 px-3 py-2 text-red-700 text-sm disabled:opacity-40" disabled={busy || !email || !confirmed || reference.trim().length < 3} onClick={() => save('revoked')}>Widerruf speichern</button>
    </div>
    {message && <p role="status" className="text-sm text-slate-700">{message}</p>}
    <p className="text-xs text-slate-500">Die Angaben werden mit Zeitpunkt und Benutzer im Auditprotokoll erfasst. Lead Factory überprüft den zugrunde liegenden Nachweis nicht unabhängig.</p>
  </section>
}
