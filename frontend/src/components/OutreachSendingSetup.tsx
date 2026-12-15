import { useCallback, useEffect, useRef, useState } from 'react'
import { CheckCircle2, AlertCircle } from 'lucide-react'
import { EmailSender } from '../lib/api'
import EmailSenderAccountEditor from './campaign/EmailSenderAccountEditor'
import EmailSenderSignatureSettings from './campaign/EmailSenderSignatureSettings'
import OutreachAccountSwitcher from './campaign/OutreachAccountSwitcher'
import OutreachDomainSettingsPanel from './campaign/OutreachDomainSettingsPanel'
import { parseOutreachSelectValue } from '../lib/outreachActiveSender'

interface OutreachSendingSetupProps {
  senders: EmailSender[]
  onSendersChange: () => void
  activeSender: EmailSender | null
  panelMode: 'account' | 'domains'
  onPanelModeChange: (mode: 'account' | 'domains') => void
  onSelectSender: (senderId: number) => void
}

export default function OutreachSendingSetup({
  senders,
  onSendersChange,
  activeSender,
  panelMode,
  onPanelModeChange,
  onSelectSender,
}: OutreachSendingSetupProps) {
  const [message, setMessage] = useState('')
  const [accountEditorOpen, setAccountEditorOpen] = useState(true)
  const accountEditorRef = useRef<HTMLDivElement>(null)

  const scrollToAccountEditor = useCallback(() => {
    onPanelModeChange('account')
    setAccountEditorOpen(true)
    requestAnimationFrame(() => {
      accountEditorRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    })
  }, [onPanelModeChange])

  useEffect(() => {
    if (senders.length === 0 && panelMode === 'account') {
      onPanelModeChange('domains')
    }
  }, [senders.length, panelMode, onPanelModeChange])

  const onSelect = (value: string) => {
    const parsed = parseOutreachSelectValue(value)
    if (parsed.panel === 'domains') {
      onPanelModeChange('domains')
      return
    }
    onPanelModeChange('account')
    onSelectSender(parsed.senderId)
  }

  return (
    <div className="outreach-settings-shell space-y-6">
      <div className="relative z-30 overflow-visible mb-2 outreach-settings-block">
        <OutreachAccountSwitcher
          senders={senders}
          activeSender={activeSender}
          panelMode={panelMode}
          onSelect={onSelect}
          onEditAccount={activeSender ? scrollToAccountEditor : undefined}
        />
        {senders.length > 0 && panelMode === 'account' && (
          <p className="text-xs text-slate-500 text-center mt-3">
            {senders.length === 1 ? 'Ein Account aktiv.' : `${senders.length} Accounts — im Dropdown wechseln.`}{' '}
            <button
              type="button"
              className="text-brand-400 hover:underline"
              onClick={() => onPanelModeChange('domains')}
            >
              + weiteren Account hinzufügen
            </button>
            {' '}(Domain Settings, unten „Account hinzufügen“)
          </p>
        )}
      </div>

      <div className={panelMode === 'domains' ? 'relative z-0 space-y-8' : 'space-y-4'}>
      {message && (
        <div className={`fancy-card p-3 text-sm flex flex-wrap items-center justify-center gap-2 outreach-settings-block ${
          message.includes('fehl') || message.includes('Fehler') || message.includes('konnte')
            ? 'text-red-300' : 'text-emerald-300'
        }`}>
          {message.includes('DNS') || message.includes('verifiziert') || message.includes('gespeichert') ? (
            <CheckCircle2 className="w-4 h-4 shrink-0" />
          ) : (
            <AlertCircle className="w-4 h-4 shrink-0" />
          )}
          {message}
        </div>
      )}

      {panelMode === 'domains' ? (
        <OutreachDomainSettingsPanel
          senders={senders}
          onSendersChange={onSendersChange}
          onMessage={setMessage}
        />
      ) : activeSender ? (
        <div className="space-y-4 outreach-settings-block">
          <div ref={accountEditorRef}>
            <EmailSenderAccountEditor
              sender={activeSender}
              onSaved={onSendersChange}
              onMessage={setMessage}
              centered
              open={accountEditorOpen}
              onOpenChange={setAccountEditorOpen}
            />
          </div>
          <EmailSenderSignatureSettings sender={activeSender} onSaved={onSendersChange} centered />
        </div>
      ) : (
        <p className="text-sm text-slate-500 text-center">
          Lege zuerst unter{' '}
          <button type="button" className="text-brand-400 hover:underline" onClick={() => onPanelModeChange('domains')}>
            Domain Settings
          </button>{' '}
          eine Domain und einen Absender an.
        </p>
      )}
      </div>
    </div>
  )
}
