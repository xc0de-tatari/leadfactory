import { useMemo, useState } from 'react'
import { Plus, Sparkles } from 'lucide-react'
import { api, Lead } from '../lib/api'
import KeynoteHint, { statusHintVariant } from './KeynoteHint'
import { estimateLeadScore } from '../lib/leadScore'

interface ManualLeadFormProps {
  onCreated: (lead: Lead) => void
  /** Wird der Kampagne automatisch zugeordnet (Checkbox). */
  autoSelect?: boolean
}

const EMPTY = {
  company_name: '',
  contact_email: '',
  email: '',
  contact_name: '',
  geschaeftsfuehrer: '',
  contact_role: '',
  city: '',
  bundesland: '',
  postal_code: '',
  street: '',
  industry: '',
  phone: '',
  website: '',
  notes: '',
}

export default function ManualLeadForm({ onCreated }: ManualLeadFormProps) {
  const [form, setForm] = useState(EMPTY)
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState('')

  const patch = (key: keyof typeof EMPTY, value: string) => {
    setForm(prev => ({ ...prev, [key]: value }))
  }

  const previewScore = useMemo(
    () =>
      estimateLeadScore({
        email: form.email || undefined,
        contact_email: form.contact_email || undefined,
        phone: form.phone || undefined,
        website: form.website || undefined,
        contact_name: form.contact_name || undefined,
        geschaeftsfuehrer: form.geschaeftsfuehrer || form.contact_name || undefined,
        street: form.street || undefined,
        postal_code: form.postal_code || undefined,
        city: form.city || undefined,
        industry: form.industry || undefined,
      }),
    [form],
  )

  const submit = async () => {
    if (!form.company_name.trim()) {
      setMsg('Firmenname ist Pflicht.')
      return
    }
    const mail = form.contact_email.trim() || form.email.trim()
    if (!mail) {
      setMsg('Mindestens eine E-Mail (Kontakt oder allgemein) für den Versand.')
      return
    }
    setBusy(true)
    setMsg('')
    try {
      const lead = await api.createLead({
        company_name: form.company_name.trim(),
        contact_email: form.contact_email.trim() || undefined,
        email: form.email.trim() || form.contact_email.trim() || undefined,
        contact_name: form.contact_name.trim() || undefined,
        geschaeftsfuehrer: (form.geschaeftsfuehrer || form.contact_name).trim() || undefined,
        contact_role: form.contact_role.trim() || undefined,
        city: form.city.trim() || undefined,
        bundesland: form.bundesland.trim() || undefined,
        postal_code: form.postal_code.trim() || undefined,
        street: form.street.trim() || undefined,
        industry: form.industry.trim() || undefined,
        phone: form.phone.trim() || undefined,
        website: form.website.trim() || undefined,
        notes: form.notes.trim() || undefined,
        source: 'manual',
        tags: ['test', 'manuell'],
        contact_email_source: 'manual',
      })
      setMsg(`Lead angelegt · Score ${lead.lead_score.toFixed(0)}`)
      setForm(EMPTY)
      onCreated(lead)
    } catch (e: unknown) {
      setMsg(e instanceof Error ? e.message : 'Speichern fehlgeschlagen')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-3">
      <p className="text-xs text-slate-500">
        Eigene Test-Leads mit Score &amp; Anrede — unabhängig von importierten Daten.
        Tag <span className="text-brand-300">test</span> für schnelles Filtern.
      </p>

      <div className="grid sm:grid-cols-2 gap-3">
        <div className="sm:col-span-2">
          <label className="text-xs text-slate-400">Unternehmen *</label>
          <input className="input mt-1" value={form.company_name} onChange={e => patch('company_name', e.target.value)} placeholder="Muster GmbH" />
        </div>
        <div>
          <label className="text-xs text-slate-400">Kontakt-E-Mail * (Versand)</label>
          <input className="input mt-1" type="email" value={form.contact_email} onChange={e => patch('contact_email', e.target.value)} placeholder="du@deine-domain.de" />
        </div>
        <div>
          <label className="text-xs text-slate-400">Weitere E-Mail</label>
          <input className="input mt-1" type="email" value={form.email} onChange={e => patch('email', e.target.value)} placeholder="info@firma.de" />
        </div>
        <div>
          <label className="text-xs text-slate-400">Ansprechpartner</label>
          <input className="input mt-1" value={form.contact_name} onChange={e => patch('contact_name', e.target.value)} placeholder="Max Mustermann" />
        </div>
        <div>
          <label className="text-xs text-slate-400">Geschäftsführer (Anrede)</label>
          <input className="input mt-1" value={form.geschaeftsfuehrer} onChange={e => patch('geschaeftsfuehrer', e.target.value)} placeholder="Maria Müller" />
        </div>
        <div>
          <label className="text-xs text-slate-400">Rolle</label>
          <input className="input mt-1" value={form.contact_role} onChange={e => patch('contact_role', e.target.value)} placeholder="GF" />
        </div>
        <div>
          <label className="text-xs text-slate-400">Branche</label>
          <input className="input mt-1" value={form.industry} onChange={e => patch('industry', e.target.value)} placeholder="Handel" />
        </div>
        <div>
          <label className="text-xs text-slate-400">Stadt</label>
          <input className="input mt-1" value={form.city} onChange={e => patch('city', e.target.value)} placeholder="Berlin" />
        </div>
        <div>
          <label className="text-xs text-slate-400">Bundesland</label>
          <input className="input mt-1" value={form.bundesland} onChange={e => patch('bundesland', e.target.value)} placeholder="Berlin" />
        </div>
        <div>
          <label className="text-xs text-slate-400">PLZ</label>
          <input className="input mt-1" value={form.postal_code} onChange={e => patch('postal_code', e.target.value)} />
        </div>
        <div>
          <label className="text-xs text-slate-400">Straße</label>
          <input className="input mt-1" value={form.street} onChange={e => patch('street', e.target.value)} />
        </div>
        <div>
          <label className="text-xs text-slate-400">Telefon</label>
          <input className="input mt-1" value={form.phone} onChange={e => patch('phone', e.target.value)} />
        </div>
        <div>
          <label className="text-xs text-slate-400">Website</label>
          <input className="input mt-1" value={form.website} onChange={e => patch('website', e.target.value)} placeholder="https://…" />
        </div>
        <div className="sm:col-span-2">
          <label className="text-xs text-slate-400">Notiz</label>
          <input className="input mt-1" value={form.notes} onChange={e => patch('notes', e.target.value)} placeholder="Interner Testlead" />
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        <div className="flex items-center gap-2 text-sm">
          <Sparkles className="w-4 h-4 text-brand-400" />
          <span className="text-slate-400">Score-Vorschau:</span>
          <span className="font-semibold text-brand-300">{previewScore}</span>
          <span className="text-xs text-slate-600">/ 100 (final nach Speichern)</span>
        </div>
        <button type="button" className="btn-primary text-sm flex items-center gap-2" disabled={busy} onClick={submit}>
          <Plus className="w-4 h-4" />
          {busy ? 'Speichert…' : 'Lead anlegen & auswählen'}
        </button>
      </div>

      {msg && (
        <KeynoteHint
          variant={msg.startsWith('Lead') ? 'success' : statusHintVariant(msg)}
          onDismiss={() => setMsg('')}
        >
          {msg}
        </KeynoteHint>
      )}
    </div>
  )
}
