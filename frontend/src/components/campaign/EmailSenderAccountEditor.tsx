import { useEffect, useState } from 'react'
import { Loader2, Pencil, Save } from 'lucide-react'
import { api, EmailSender } from '../../lib/api'
import { OUTREACH_MAX_SENDER_DAILY } from '../../lib/leadImport'
import { notifyApiError, notifySuccess } from '../../lib/notify'

type Props = {
  sender: EmailSender
  onSaved: () => void
  onMessage?: (msg: string) => void
  /** Ausklappbar — Standard: offen */
  defaultOpen?: boolean
  open?: boolean
  onOpenChange?: (open: boolean) => void
  centered?: boolean
}

export default function EmailSenderAccountEditor({
  sender,
  onSaved,
  onMessage,
  defaultOpen = true,
  open: openControlled,
  onOpenChange,
  centered = false,
}: Props) {
  const [openInternal, setOpenInternal] = useState(defaultOpen)
  const open = openControlled ?? openInternal
  const setOpen = (v: boolean) => {
    onOpenChange?.(v)
    if (openControlled === undefined) setOpenInternal(v)
  }
  const [fromName, setFromName] = useState(sender.from_name || '')
  const [dailyLimit, setDailyLimit] = useState(sender.daily_limit)
  const [isActive, setIsActive] = useState(sender.is_active)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    setFromName(sender.from_name || '')
    setDailyLimit(sender.daily_limit)
    setIsActive(sender.is_active)
  }, [sender.id, sender.from_name, sender.daily_limit, sender.is_active])

  const save = async () => {
    const limit = Math.min(OUTREACH_MAX_SENDER_DAILY, Math.max(1, Math.round(dailyLimit) || 1))
    setSaving(true)
    try {
      await api.updateEmailSender(sender.id, {
        from_name: fromName.trim(),
        daily_limit: limit,
        is_active: isActive,
      })
      notifySuccess(`Account ${sender.from_email} aktualisiert`)
      onMessage?.(`Account gespeichert — Limit: ${limit}/Tag`)
      onSaved()
    } catch (e) {
      notifyApiError(e, 'Account speichern')
      onMessage?.(e instanceof Error ? e.message : 'Speichern fehlgeschlagen')
    } finally {
      setSaving(false)
    }
  }

  const dirty =
    fromName !== (sender.from_name || '') ||
    dailyLimit !== sender.daily_limit ||
    isActive !== sender.is_active

  return (
    <div className={`fancy-card p-4 sm:p-5 outreach-settings-block ${centered ? 'text-center max-w-xl mx-auto w-full' : ''}`}>
      <div className={`flex flex-wrap items-center gap-3 mb-3 ${centered ? 'justify-center' : 'justify-between'}`}>
        <div className={centered ? '' : 'min-w-0 flex-1'}>
          <p className="text-[10px] uppercase tracking-wider text-slate-500 font-semibold">
            Account-Einstellungen
          </p>
          <p className="text-xs text-slate-500 mt-0.5 truncate">{sender.from_email}</p>
        </div>
        <button
          type="button"
          className="btn-secondary text-xs inline-flex items-center gap-1.5 shrink-0"
          onClick={() => setOpen(!open)}
          aria-expanded={open}
        >
          <Pencil className="w-3.5 h-3.5" />
          {open ? 'Einklappen' : 'Bearbeiten'}
        </button>
      </div>

      {!open && (
        <p className="text-sm text-slate-400">
          <span className="text-slate-300 font-medium">{sender.from_name || '—'}</span>
          {' · '}
          max. {sender.daily_limit} E-Mails/Tag
          {!sender.is_active && (
            <span className="text-amber-400/90"> · Pausiert</span>
          )}
        </p>
      )}

      {open && (
        <div className={`sender-setup-card mt-3 ${saving ? 'sender-setup-card--busy' : ''}`}>
          <div className="sender-setup-grid">
            <div className="sender-field">
              <label className="sender-field-label">E-Mail (fest)</label>
              <input className="input opacity-70 cursor-not-allowed" value={sender.from_email} readOnly />
            </div>
            <div className="sender-field">
              <label className="sender-field-label">Anzeigename</label>
              <input
                className="input"
                placeholder="z. B. Lead Factory"
                value={fromName}
                disabled={saving}
                onChange={e => setFromName(e.target.value)}
              />
            </div>
          </div>
          <div className="sender-field">
            <label className="sender-field-label">Max. E-Mails pro Tag</label>
            <input
              type="number"
              min={1}
              max={OUTREACH_MAX_SENDER_DAILY}
              className="input"
              value={dailyLimit}
              disabled={saving}
              onChange={e => setDailyLimit(Number(e.target.value))}
            />
            <p className="text-[11px] text-slate-500 mt-1">
              Max. {OUTREACH_MAX_SENDER_DAILY} E-Mails/Tag pro Account (Plattform-Schutz)
            </p>
          </div>
          <label className={`flex items-center gap-2 text-sm text-slate-300 cursor-pointer ${centered ? 'justify-center' : ''}`}>
            <input
              type="checkbox"
              className="rounded border-slate-600"
              checked={isActive}
              disabled={saving}
              onChange={e => setIsActive(e.target.checked)}
            />
            Account aktiv (für Kampagnen-Versand)
          </label>
          <div className={`flex flex-wrap gap-2 pt-1 ${centered ? 'justify-center' : ''}`}>
            <button
              type="button"
              className="btn-primary text-sm inline-flex items-center gap-2"
              disabled={saving || !dirty}
              onClick={() => void save()}
            >
              {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
              Änderungen speichern
            </button>
            <span className="text-[11px] text-slate-600 self-center">Provider: {sender.provider}</span>
          </div>
        </div>
      )}
    </div>
  )
}
