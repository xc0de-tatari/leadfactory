import { useMemo } from 'react'
import { Globe, Mail, Pencil } from 'lucide-react'
import type { EmailSender } from '../../lib/api'
import FancySelect, { type FancySelectOption } from '../FancySelect'
import {
  OUTREACH_PANEL_DOMAINS,
  outreachSenderOptionValue,
} from '../../lib/outreachActiveSender'

type PanelMode = 'account' | 'domains'

type Props = {
  senders: EmailSender[]
  activeSender: EmailSender | null
  panelMode?: PanelMode
  onSelect: (value: string) => void
  /** Kompakt in der Outreach-Kopfzeile */
  compact?: boolean
  /** Klick auf angezeigte E-Mail → Account-Einstellungen */
  onOpenAccountSettings?: () => void
  /** Account bearbeiten (Name, Limit) — Outreach-Setup */
  onEditAccount?: () => void
  className?: string
}

export default function OutreachAccountSwitcher({
  senders,
  activeSender,
  panelMode = 'account',
  onSelect,
  compact = false,
  onOpenAccountSettings,
  onEditAccount,
  className = '',
}: Props) {
  const options: FancySelectOption[] = useMemo(() => {
    const accountOpts = senders.map(s => ({
      value: outreachSenderOptionValue(s.id),
      label: s.from_email,
      hint: s.has_signature ? 'Signatur' : s.from_name || undefined,
    }))
    return [
      ...accountOpts,
      { value: OUTREACH_PANEL_DOMAINS, label: 'Domain Settings', hint: 'SPF · DNS' },
    ]
  }, [senders])

  const selectValue =
    panelMode === 'domains'
      ? OUTREACH_PANEL_DOMAINS
      : activeSender
        ? outreachSenderOptionValue(activeSender.id)
        : senders.length > 0
          ? outreachSenderOptionValue(senders[0].id)
          : OUTREACH_PANEL_DOMAINS

  if (compact) {
    return (
      <div
        className={`inline-flex items-center gap-2 rounded-xl border border-slate-700/80 bg-slate-800/60 backdrop-blur-sm px-2 py-1.5 shrink-0 ${className}`}
      >
        <Mail className="w-4 h-4 text-brand-400 shrink-0" aria-hidden />
        <button
          type="button"
          className="text-sm font-semibold text-slate-100 truncate max-w-[10rem] sm:max-w-[14rem] hidden sm:block hover:text-brand-200 text-left"
          title="Account bearbeiten (Name, Limit)"
          onClick={() => {
            if (activeSender && onOpenAccountSettings) onOpenAccountSettings()
            else onSelect(OUTREACH_PANEL_DOMAINS)
          }}
        >
          {activeSender?.from_email ?? 'Account'}
        </button>
        {activeSender && onEditAccount && (
          <button
            type="button"
            className="p-1.5 rounded-lg text-slate-500 hover:text-brand-200 hover:bg-brand-500/10 shrink-0"
            title="Account bearbeiten"
            aria-label="Account bearbeiten"
            onClick={() => {
              onOpenAccountSettings?.()
              onEditAccount()
            }}
          >
            <Pencil className="w-4 h-4" />
          </button>
        )}
        <FancySelect
          value={selectValue}
          onChange={onSelect}
          options={options}
          placeholder="Account wählen…"
          className="min-w-[10.5rem] sm:min-w-[12rem] border-0 bg-transparent shadow-none p-0"
          emptyLabel="Domain Settings"
        />
      </div>
    )
  }

  return (
    <div className={`fancy-card p-4 sm:p-5 relative z-30 overflow-visible text-center ${className}`}>
      <div className="flex flex-col items-center gap-4">
        <div className="flex flex-col items-center gap-3 max-w-xl w-full">
          <div className="w-10 h-10 rounded-xl bg-brand-500/10 border border-brand-500/25 flex items-center justify-center shrink-0">
            {panelMode === 'domains' ? (
              <Globe className="w-5 h-5 text-brand-400" />
            ) : (
              <Mail className="w-5 h-5 text-brand-400" />
            )}
          </div>
          <div className="min-w-0 w-full">
            {panelMode === 'account' && activeSender ? (
              <>
                <p className="text-[10px] uppercase tracking-wider text-slate-500 font-semibold">
                  Aktiver Account
                </p>
                <p className="text-base sm:text-lg font-bold text-slate-100 truncate">
                  {activeSender.from_email}
                </p>
                {(activeSender.from_name || activeSender.has_signature) && (
                  <p className="text-xs text-slate-500 mt-0.5 truncate">
                    {activeSender.from_name}
                    {activeSender.has_signature && (
                      <span className="text-brand-400/90"> · Signatur gespeichert</span>
                    )}
                  </p>
                )}
              </>
            ) : panelMode === 'account' ? (
              <>
                <p className="text-[10px] uppercase tracking-wider text-slate-500 font-semibold">
                  Aktiver Account
                </p>
                <p className="text-sm text-slate-400">Noch kein Absender — Domain Settings öffnen.</p>
              </>
            ) : (
              <>
                <p className="text-[10px] uppercase tracking-wider text-slate-500 font-semibold">
                  Bereich
                </p>
                <p className="text-base sm:text-lg font-bold text-slate-100">Domain Settings</p>
                <p className="text-xs text-slate-500 mt-0.5">SPF, DKIM, DNS &amp; neue Absender</p>
              </>
            )}
          </div>
        </div>
        <div className="w-full max-w-xs mx-auto shrink-0 relative z-[210]">
          <FancySelect
            value={selectValue}
            onChange={onSelect}
            options={options}
            placeholder="Account wählen…"
            className="w-full"
            emptyLabel="Keine Accounts"
          />
          {senders.length > 1 && panelMode === 'account' && (
            <p className="text-[11px] text-slate-500 mt-2">
              {senders.length} Absender im Dropdown — jeweils eigene Signatur &amp; Tageslimit.
            </p>
          )}
        </div>
        {panelMode === 'account' && activeSender && onEditAccount && (
          <button
            type="button"
            className="btn-secondary text-sm inline-flex items-center gap-2"
            onClick={onEditAccount}
          >
            <Pencil className="w-4 h-4" />
            Account bearbeiten
          </button>
        )}
      </div>
    </div>
  )
}
