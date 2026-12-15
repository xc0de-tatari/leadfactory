import { useRef, useState } from 'react'
import Logo from '../components/Logo'
import LegalFooterLinks from '../components/LegalFooterLinks'
import { apiFetchUrl } from '../lib/api'

const STORAGE = 'lf_cancellation_submission'
type Form = { full_name: string; email: string; contract_reference: string; cancellation_type: 'ordinary' | 'extraordinary'; reason: string; requested_end_date: string; website: string }
type Receipt = { reference: string; received_at: string; receipt_text: string; email_status: string }
const empty: Form = { full_name: '', email: '', contract_reference: '', cancellation_type: 'ordinary', reason: '', requested_end_date: '', website: '' }
function saved() { try { return JSON.parse(sessionStorage.getItem(STORAGE) || 'null') } catch { return null } }

export default function CancellationPage() {
  const attempt = useRef<{ fingerprint: string; request_id: string } | null>(saved())
  const [form, setForm] = useState<Form>(() => saved()?.form || empty)
  const [receipt, setReceipt] = useState<Receipt | null>(null)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  function change<K extends keyof Form>(key: K, value: Form[K]) { setForm(previous => ({ ...previous, [key]: value })) }
  async function submit(event: React.FormEvent) {
    event.preventDefault()
    setSending(true)
    setError('')
    const payload = { ...form, email: form.email.trim().toLowerCase(), requested_end_date: form.requested_end_date || null, reason: form.reason.trim() || null }
    const fingerprint = JSON.stringify(payload)
    const previous = attempt.current || saved()
    const request_id = previous?.fingerprint === fingerprint ? previous.request_id : crypto.randomUUID()
    attempt.current = { fingerprint, request_id }
    try { sessionStorage.setItem(STORAGE, JSON.stringify({ form, fingerprint, request_id })) } catch { /* Storage may be disabled; in-memory retry identity still works. */ }
    try {
      const response = await fetch(apiFetchUrl('/api/cancellations'), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...payload, request_id }) })
      const result = await response.json()
      if (!response.ok) throw new Error(typeof result.message === 'string' ? result.message : 'Bitte prüfen Sie Ihre Angaben und versuchen Sie es erneut.')
      setReceipt(result)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Übermittlung derzeit nicht möglich. Bitte mit denselben Angaben erneut versuchen.')
    } finally { setSending(false) }
  }
  function download() {
    if (!receipt) return
    const url = URL.createObjectURL(new Blob([receipt.receipt_text], { type: 'text/plain;charset=utf-8' }))
    const link = document.createElement('a')
    link.href = url
    link.download = `leadfactory-kuendigung-${receipt.reference}.txt`
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  return <main className="min-h-screen bg-slate-950 text-slate-100 px-5 py-10">
    <div className="max-w-2xl mx-auto space-y-7">
      <a href="/" aria-label="LeadFactory Startseite"><Logo size="sm" /></a>
      <header><h1 className="text-3xl font-semibold">Vertrag kündigen</h1>
        <p className="mt-3 text-slate-300">Hier können Sie Ihre Kündigung ohne Anmeldung abgeben. Bitte bezeichnen Sie den Vertrag so, dass wir ihn zuordnen können.</p></header>
      {receipt ? <section className="space-y-5" aria-live="polite">
        <h2 className="text-xl font-semibold">Ihre Kündigungserklärung ist eingegangen.</h2>
        <p>Eingang: {new Date(receipt.received_at).toLocaleString('de-DE', { timeZone: 'Europe/Berlin' })} Uhr (Berlin)</p>
        <p className="text-sm break-all">Referenz: {receipt.reference}</p>
        <p className="text-slate-300">Wir prüfen die Zuordnung und bestätigen den Beendigungszeitpunkt gesondert. Ihr oben bestätigter Eingang bleibt maßgeblich. Sie müssen die Erklärung nicht erneut abgeben.</p>
        <p className="text-sm text-slate-400">{receipt.email_status === 'accepted' ? 'Die Eingangsbestätigung wurde an den E-Mail-Versanddienst übergeben.' : 'Die E-Mail-Zustellung ist noch nicht bestätigt. Ihr Eingang ist gespeichert; laden Sie die Bestätigung hier herunter.'}</p>
        <button type="button" className="btn-primary" onClick={download}>Eingangsbestätigung als Textdatei speichern</button>
        <details><summary className="cursor-pointer">Gespeicherte Erklärung ansehen</summary><pre className="whitespace-pre-wrap font-sans text-sm mt-4">{receipt.receipt_text}</pre></details>
      </section> : <form onSubmit={e => void submit(e)} className="space-y-5">
        <div><label htmlFor="cancel-name" className="block mb-2">Ihr vollständiger Name</label><input id="cancel-name" className="input w-full" autoComplete="name" required minLength={2} maxLength={160} value={form.full_name} onChange={e => change('full_name', e.target.value)} /></div>
        <div><label htmlFor="cancel-email" className="block mb-2">E-Mail für die Eingangsbestätigung</label><input id="cancel-email" className="input w-full" type="email" autoComplete="email" required maxLength={320} value={form.email} onChange={e => change('email', e.target.value)} /></div>
        <div><label htmlFor="cancel-reference" className="block mb-2">Vertrag, Rechnungsnummer oder Workspace</label><input id="cancel-reference" className="input w-full" required minLength={3} maxLength={200} value={form.contract_reference} onChange={e => change('contract_reference', e.target.value)} aria-describedby="reference-help" /><p id="reference-help" className="text-xs text-slate-400 mt-2">Zum Beispiel die Vertragsreferenz aus Ihrer Bestätigung oder der Workspace-Name. Eine Vertragsnummer ist nicht zwingend erforderlich.</p></div>
        <div><label htmlFor="cancel-type" className="block mb-2">Art der Kündigung</label><select id="cancel-type" className="input w-full" value={form.cancellation_type} onChange={e => change('cancellation_type', e.target.value as Form['cancellation_type'])}><option value="ordinary">Ordentliche Kündigung</option><option value="extraordinary">Außerordentliche Kündigung</option></select></div>
        <div><label htmlFor="cancel-reason" className="block mb-2">Kündigungsgrund {form.cancellation_type === 'ordinary' ? '(freiwillig)' : ''}</label><textarea id="cancel-reason" className="input w-full" rows={3} required={form.cancellation_type === 'extraordinary'} maxLength={2000} value={form.reason} onChange={e => change('reason', e.target.value)} /></div>
        <div><label htmlFor="cancel-date" className="block mb-2">Gewünschter Beendigungszeitpunkt (freiwillig)</label><input id="cancel-date" className="input w-full" type="date" value={form.requested_end_date} onChange={e => change('requested_end_date', e.target.value)} /><p className="text-xs text-slate-400 mt-2">Ohne Angabe erklären Sie die Kündigung zum frühestmöglichen Zeitpunkt.</p></div>
        <div aria-hidden="true" className="hidden"><label htmlFor="cancel-website">Website</label><input id="cancel-website" tabIndex={-1} autoComplete="off" value={form.website} onChange={e => change('website', e.target.value)} /></div>
        <section className="rounded-xl border border-slate-700 p-4 text-sm space-y-2"><h2 className="font-semibold">Bestätigung Ihrer Erklärung</h2><p>Mit „jetzt kündigen“ übermitteln Sie die oben bezeichnete Kündigung an Muster GmbH. Die Erklärung wird mit Datum und Uhrzeit gespeichert und kann anschließend heruntergeladen werden.</p></section>
        {error && <p role="alert" className="text-red-300">{error}</p>}
        <button type="submit" className="btn-primary w-full" disabled={sending}>jetzt kündigen</button>
        {sending && <p role="status" className="text-sm text-slate-400">Ihre Erklärung wird übermittelt…</p>}
      </form>}
      <p className="text-sm text-slate-400">Bei technischen Problemen können Sie Ihre Kündigung auch an <a href="mailto:hello@example.com" className="underline">hello@example.com</a> senden. Diese Funktion betrifft die Kündigung; Ihr gesetzliches Widerrufsrecht bleibt unberührt.</p>
      <LegalFooterLinks />
    </div>
  </main>
}
