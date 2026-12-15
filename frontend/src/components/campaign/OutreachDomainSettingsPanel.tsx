import { useCallback, useEffect, useRef, useState, type Dispatch, type SetStateAction } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  ExternalLink,
  Globe,
  Info,
  Loader2,
  Mail,
  Plus,
  RefreshCw,
  Shield,
  Sparkles,
  User,
} from 'lucide-react'
import { api, DomainSetupHelp, EmailSender, SendingDomain } from '../../lib/api'
import DnsRecordGuide from './DnsRecordGuide'
import KeynoteHint from '../KeynoteHint'

type ActivityPhase = 'loading' | 'success' | 'info' | 'warn' | 'error'

type ActivityStep = {
  id: string
  phase: ActivityPhase
  title: string
  detail?: string
}

function delay(ms: number) {
  return new Promise<void>(resolve => setTimeout(resolve, ms))
}

function pushActivity(
  setActivity: Dispatch<SetStateAction<ActivityStep[]>>,
  step: Omit<ActivityStep, 'id'>,
) {
  setActivity(prev => [...prev, { ...step, id: `${Date.now()}-${prev.length}` }])
}

function DomainActivityFeed({ steps }: { steps: ActivityStep[] }) {
  if (!steps.length) return null
  return (
    <div className="domain-activity-feed" role="status" aria-live="polite">
      <p className="domain-activity-feed-title">
        <Sparkles className="w-3.5 h-3.5 text-brand-400" />
        Status
      </p>
      <ul className="domain-activity-feed-list">
        {steps.map((step, i) => {
          const isLast = i === steps.length - 1
          const Icon =
            step.phase === 'loading'
              ? Loader2
              : step.phase === 'success'
                ? CheckCircle2
                : step.phase === 'error'
                  ? AlertCircle
                  : Info
          return (
            <li
              key={step.id}
              className={`domain-activity-item domain-activity-item--${step.phase} ${
                isLast ? 'domain-activity-item--active' : ''
              }`}
            >
              <span className="domain-activity-icon">
                <Icon
                  className={`w-4 h-4 shrink-0 ${
                    step.phase === 'loading' ? 'animate-spin text-brand-400' : ''
                  }`}
                />
              </span>
              <div className="min-w-0 text-left">
                <p className="domain-activity-title">{step.title}</p>
                {step.detail && <p className="domain-activity-detail">{step.detail}</p>}
              </div>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

function DomainStatusBadge({ status }: { status: string }) {
  const label =
    status === 'verified'
      ? 'Verifiziert'
      : status === 'failed'
        ? 'Fehlgeschlagen'
        : status === 'pending'
          ? 'Ausstehend'
          : status
  return (
    <span className={`domain-status-pill domain-status-pill--${status === 'verified' ? 'ok' : status === 'failed' ? 'fail' : 'wait'}`}>
      {status === 'verified' && <CheckCircle2 className="w-3 h-3" />}
      {status === 'pending' && <Loader2 className="w-3 h-3 animate-spin" />}
      {status === 'failed' && <AlertCircle className="w-3 h-3" />}
      {label}
    </span>
  )
}

function DomainRowCard({
  domain: d,
  verifying,
  autoWatching,
  onVerify,
}: {
  domain: SendingDomain
  verifying: boolean
  autoWatching?: boolean
  onVerify: () => void
}) {
  const statusKey =
    d.status === 'verified' ? 'verified' : d.status === 'failed' ? 'failed' : 'pending'

  return (
    <li className="domain-card">
      <div className="domain-card-row">
        <div className={`domain-card-identity domain-card-identity--${statusKey}`}>
          <div className="domain-card-icon-wrap">
            <Globe className="w-5 h-5" />
          </div>
          <div className="min-w-0 text-left">
            <p className="domain-card-name">{d.domain}</p>
            <DomainStatusBadge status={d.status} />
          </div>
        </div>
        <button
          type="button"
          className="domain-dns-btn"
          disabled={verifying}
          onClick={onVerify}
          title={autoWatching ? 'Automatische Prüfung läuft' : undefined}
        >
          {verifying ? (
            <Loader2 className="w-3.5 h-3.5 animate-spin" />
          ) : (
            <RefreshCw className={`w-3.5 h-3.5 ${autoWatching ? 'text-brand-400' : ''}`} />
          )}
          {verifying ? 'Prüft…' : autoWatching ? 'Auto' : 'DNS prüfen'}
        </button>
      </div>
      {d.dns_records?.length > 0 && d.status !== 'verified' && (
        <DnsRecordGuide domainName={d.domain} records={d.dns_records} />
      )}
    </li>
  )
}

function DomainsSkeleton() {
  return (
    <div className="domain-list-skeleton outreach-settings-block" aria-hidden>
      {[0, 1].map(i => (
        <div key={i} className="domain-skeleton-card">
          <div className="domain-skeleton-shine" />
        </div>
      ))}
    </div>
  )
}

type Props = {
  senders: EmailSender[]
  onSendersChange: () => void
  onMessage: (msg: string) => void
}

export default function OutreachDomainSettingsPanel({ onSendersChange, onMessage }: Props) {
  const [domains, setDomains] = useState<SendingDomain[]>([])
  const [help, setHelp] = useState<DomainSetupHelp | null>(null)
  const [domainInput, setDomainInput] = useState('')
  const [listLoading, setListLoading] = useState(true)
  const [addingDomain, setAddingDomain] = useState(false)
  const [verifyingId, setVerifyingId] = useState<number | null>(null)
  const [creatingSender, setCreatingSender] = useState(false)
  const [activity, setActivity] = useState<ActivityStep[]>([])
  const [autoVerifying, setAutoVerifying] = useState(false)
  const autoWatchAnnounced = useRef(false)

  const [newSenderEmail, setNewSenderEmail] = useState('')
  const [newSenderName, setNewSenderName] = useState('')
  const [newSenderLimit, setNewSenderLimit] = useState(80)

  const load = useCallback(async () => {
    setListLoading(true)
    try {
      const [d, h] = await Promise.all([
        api.getSendingDomains(),
        api.getDomainSetupHelp(),
      ])
      setDomains(d)
      setHelp(h)
    } catch {
      setDomains([])
    } finally {
      setListLoading(false)
    }
  }, [])

  useEffect(() => { void load() }, [load])

  const isPendingStatus = (status: string) =>
    status !== 'verified' && status !== 'failed'

  const pollDomainVerification = useCallback(
    async (opts?: { silent?: boolean; domainIds?: number[] }) => {
      const targets = (opts?.domainIds?.length
        ? domains.filter(d => opts.domainIds!.includes(d.id))
        : domains.filter(d => isPendingStatus(d.status))
      )
      if (!targets.length) return

      if (!opts?.silent) setAutoVerifying(true)
      let anyVerified = false
      try {
        for (const d of targets) {
          const updated = await api.verifySendingDomain(d.id)
          if (updated.status === 'verified') {
            anyVerified = true
            pushActivity(setActivity, {
              phase: 'success',
              title: 'Verifiziert',
              detail: `${updated.domain} ist bereit für Absender.`,
            })
          }
        }
        const fresh = await api.getSendingDomains()
        setDomains(fresh)
        if (!anyVerified && !opts?.silent) {
          const stillPending = fresh.some(d => isPendingStatus(d.status))
          if (stillPending) {
            pushActivity(setActivity, {
              phase: 'info',
              title: 'Noch nicht verifiziert',
              detail: 'DNS kann einige Minuten brauchen — wir prüfen weiter automatisch.',
            })
          }
        }
      } catch {
        if (!opts?.silent) {
          pushActivity(setActivity, {
            phase: 'warn',
            title: 'Prüfung vorübergehend nicht erreichbar',
            detail: 'Gleich erneut — oder „DNS prüfen“ manuell.',
          })
        }
      } finally {
        if (!opts?.silent) setAutoVerifying(false)
      }
    },
    [domains],
  )

  const pendingSignature = domains
    .filter(d => isPendingStatus(d.status))
    .map(d => `${d.id}:${d.status}`)
    .join(',')

  useEffect(() => {
    if (!pendingSignature) {
      autoWatchAnnounced.current = false
      return
    }
    if (!autoWatchAnnounced.current) {
      autoWatchAnnounced.current = true
      pushActivity(setActivity, {
        phase: 'info',
        title: 'Als Nächstes: DNS beim Anbieter',
        detail: 'Einträge bei GoDaddy/IONOS einfügen — dann erkennen wir „Verifiziert“ automatisch.',
      })
    }
    setAutoVerifying(true)
    const run = () => void pollDomainVerification({ silent: true })
    run()
    const interval = window.setInterval(run, 12_000)
    return () => {
      window.clearInterval(interval)
      setAutoVerifying(false)
    }
  }, [pendingSignature, pollDomainVerification])

  const addDomain = async () => {
    const name = domainInput.trim()
    if (!name) return
    setAddingDomain(true)
    onMessage('')
    setActivity([])
    pushActivity(setActivity, {
      phase: 'loading',
      title: 'Verbindung zu Resend…',
      detail: name,
    })
    try {
      await delay(320)
      pushActivity(setActivity, { phase: 'loading', title: 'Domain wird registriert…' })
      const created = await api.registerSendingDomain(name)
      setDomainInput('')
      pushActivity(setActivity, {
        phase: 'success',
        title: 'Domain angelegt',
        detail: created.domain,
      })
      pushActivity(setActivity, { phase: 'loading', title: 'DNS-Einträge werden geladen…' })
      await load()
      pushActivity(setActivity, {
        phase: 'info',
        title: 'Domain angelegt',
        detail: 'Trage die DNS-Zeilen unten bei GoDaddy/IONOS ein — danach wird geprüft.',
      })
      await pollDomainVerification({ silent: true, domainIds: [created.id] })
    } catch (e: unknown) {
      pushActivity(setActivity, {
        phase: 'error',
        title: 'Anlegen fehlgeschlagen',
        detail: e instanceof Error ? e.message : 'Unbekannter Fehler',
      })
      onMessage(e instanceof Error ? e.message : 'Domain konnte nicht angelegt werden')
    } finally {
      setAddingDomain(false)
    }
  }

  const verifyDomain = async (id: number) => {
    const domainName = domains.find(d => d.id === id)?.domain
    setVerifyingId(id)
    onMessage('')
    pushActivity(setActivity, {
      phase: 'loading',
      title: 'DNS wird geprüft…',
      detail: domainName,
    })
    try {
      const updated = await api.verifySendingDomain(id)
      await load()
      if (updated.status === 'verified') {
        pushActivity(setActivity, {
          phase: 'success',
          title: 'Verifiziert',
          detail: `${updated.domain} ist bereit für Absender.`,
        })
        onMessage('')
      } else {
        pushActivity(setActivity, {
          phase: 'warn',
          title: 'Noch nicht verifiziert',
          detail: 'DNS kann einige Minuten brauchen — gleich erneut prüfen.',
        })
      }
    } catch (e: unknown) {
      pushActivity(setActivity, {
        phase: 'error',
        title: 'Prüfung fehlgeschlagen',
        detail: e instanceof Error ? e.message : 'Bitte später erneut versuchen',
      })
      onMessage(e instanceof Error ? e.message : 'Prüfung fehlgeschlagen')
    } finally {
      setVerifyingId(null)
    }
  }

  const verifiedDomains = domains.filter(d => d.status === 'verified')
  const canAddSender = verifiedDomains.length > 0 || domains.length === 0

  return (
    <div className="space-y-8 text-center">
      {help && (
        <div className="domain-setup-guide outreach-settings-block text-left">
          <p className="domain-setup-guide-kicker">So funktioniert es</p>
          <p className="domain-setup-guide-lead">
            {help.setup_overview ??
              'Domain hier anlegen — Leadforge übernimmt die Technik. Kein eigener Resend-Account nötig.'}
          </p>
          <div className="domain-setup-guide-highlight">
            <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
            <p className="text-sm text-slate-200 leading-relaxed">
              {help.no_own_resend_note ??
                'Kein Resend-Konto, kein API-Key, kein Webhook von dir — nur Domain + DNS beim Anbieter.'}
            </p>
          </div>
          <div className="domain-setup-guide-highlight domain-setup-guide-highlight--dns">
            <Info className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
            <p className="text-sm text-slate-200 leading-relaxed">
              <span className="font-semibold text-amber-200/90">DNS manuell beim Anbieter: </span>
              {help.dns_required_note ??
                'Die SPF/DKIM-Zeilen musst du einmal bei GoDaddy, IONOS oder Cloudflare eintragen — kopieren von unten.'}
            </p>
          </div>
          <ol className="domain-setup-steps">
            {(help.setup_steps ?? []).map(s => (
              <li key={s.step} className="domain-setup-step">
                <span className="domain-setup-step-num">{s.step}</span>
                <div>
                  <p className="domain-setup-step-title">{s.title}</p>
                  <p className="domain-setup-step-text">{s.text}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      )}

      {help && (
        <div className="fancy-card p-5 space-y-6 border-brand-500/20 outreach-settings-block">
          <div className="outreach-settings-row">
            <Mail className="w-5 h-5 text-brand-400 shrink-0" />
            <div className="max-w-xl">
              <p className="font-semibold text-sm text-brand-200">Outlook & Gmail</p>
              <p className="text-sm text-slate-400 mt-1 leading-relaxed">{help.outlook_gmail_note}</p>
            </div>
          </div>
          <div className="outreach-settings-row">
            <Globe className="w-5 h-5 text-emerald-400 shrink-0" />
            <div className="space-y-4 max-w-xl w-full">
              <p className="font-semibold text-sm">Welche Domain für Versand?</p>
              {help.domain_strategy.map(item => (
                <div key={item.title} className="text-sm rounded-xl border border-slate-800/80 bg-slate-950/40 p-4">
                  <p className="text-slate-200 font-medium">
                    {item.title}
                    <span className="ml-2 text-[10px] uppercase text-brand-400">{item.recommendation}</span>
                  </p>
                  <p className="text-slate-500 mt-1 leading-relaxed">{item.text}</p>
                </div>
              ))}
            </div>
          </div>
          <p className="text-xs text-slate-500 flex items-center justify-center gap-2 max-w-xl mx-auto">
            <Info className="w-3.5 h-3.5 shrink-0" />
            {help.recipient_note}
          </p>
        </div>
      )}

      <div className="outreach-settings-block">
        <h2 className="text-xl font-bold flex items-center justify-center gap-2">
          <Shield className="w-5 h-5 text-brand-400" />
          Versand-Domain (SPF / DKIM)
        </h2>
        <p className="text-sm text-slate-500 mt-2 max-w-xl mx-auto leading-relaxed">
          Ältere oder separate Domain ist oft besser als die Haupt-Website — du kannst aber jede Domain nutzen,
          die du in DNS verwalten kannst.
        </p>
      </div>

      <div className={`domain-add-card outreach-settings-block ${addingDomain ? 'domain-add-card--busy' : ''}`}>
        <label className="domain-add-label">Domain hinzufügen</label>
        <div className="domain-add-row">
          <input
            className="input domain-add-input"
            placeholder="z.B. out.alte-marke.de oder mail.deinefirma.de"
            value={domainInput}
            disabled={addingDomain}
            onChange={e => setDomainInput(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && !addingDomain && void addDomain()}
          />
          <button
            type="button"
            className="btn-primary text-sm domain-add-btn"
            disabled={addingDomain || !domainInput.trim()}
            onClick={() => void addDomain()}
          >
            {addingDomain ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                Wird angelegt…
              </>
            ) : (
              <>
                <Plus className="w-4 h-4" />
                Anlegen
              </>
            )}
          </button>
        </div>
        <p className="text-xs text-slate-500 max-w-lg mx-auto mt-3">
          Schritt 1 von 4 — danach die DNS-Zeilen bei GoDaddy, IONOS oder Cloudflare einfügen (siehe Anleitung oben).
        </p>
        {addingDomain && <div className="domain-add-progress" aria-hidden />}
        <DomainActivityFeed steps={activity} />
      </div>

      {listLoading ? (
        <DomainsSkeleton />
      ) : (
        <>
          {pendingSignature && (
            <div className="domain-auto-verify-banner outreach-settings-block" role="status">
              <Loader2 className="w-4 h-4 animate-spin text-brand-400 shrink-0" />
              <span>
                {autoVerifying ? 'Prüfe DNS…' : 'Warte auf DNS-Einträge'}
                {' '}
                <span className="text-slate-500">
                  (nach Eintrag bei GoDaddy/IONOS — alle 12 Sek. bis „Verifiziert“)
                </span>
              </span>
            </div>
          )}
          <ul className="domain-list outreach-settings-block">
          {domains.map(d => (
            <DomainRowCard
              key={d.id}
              domain={d}
              verifying={verifyingId === d.id}
              autoWatching={isPendingStatus(d.status) && autoVerifying}
              onVerify={() => void verifyDomain(d.id)}
            />
          ))}
          {domains.length === 0 && !addingDomain && (
            <li className="domain-empty-state">
              <Globe className="w-8 h-8 text-slate-600 mx-auto mb-2" />
              <p className="text-sm text-slate-500">Noch keine Versand-Domain — oben anlegen.</p>
            </li>
          )}
          </ul>
        </>
      )}

      <div className="sender-setup-section outreach-settings-block">
        <div className="sender-setup-header">
          <div className="sender-setup-icon">
            <User className="w-5 h-5 text-brand-300" />
          </div>
          <div>
            <h3 className="text-lg font-bold text-slate-100">Neuer Absender-Account</h3>
            <p className="text-sm text-slate-500 mt-0.5">
              Nur Adressen von verifizierten Domains
              {verifiedDomains.length > 0 && (
                <span className="text-brand-400/90"> · {verifiedDomains.map(d => d.domain).join(', ')}</span>
              )}
            </p>
          </div>
        </div>

        <div className={`sender-setup-card ${creatingSender ? 'sender-setup-card--busy' : ''}`}>
          <div className="sender-setup-grid">
            <div className="sender-field">
              <label className="sender-field-label">E-Mail</label>
              <input
                className="input"
                placeholder="sales@deine-domain.de"
                value={newSenderEmail}
                disabled={creatingSender}
                onChange={e => setNewSenderEmail(e.target.value)}
              />
            </div>
            <div className="sender-field">
              <label className="sender-field-label">Anzeigename</label>
              <input
                className="input"
                placeholder="z. B. Lead Factory"
                value={newSenderName}
                disabled={creatingSender}
                onChange={e => setNewSenderName(e.target.value)}
              />
            </div>
          </div>
          <div className="sender-field">
            <label className="sender-field-label">Max. E-Mails pro Tag</label>
            <input
              type="number"
              min={1}
              max={500}
              className="input"
              value={newSenderLimit}
              disabled={creatingSender}
              onChange={e => setNewSenderLimit(Number(e.target.value))}
            />
            <p className="text-[11px] text-slate-500 mt-1">Warm-up-Limit (Standard 80)</p>
          </div>
          {!canAddSender && (
            <KeynoteHint variant="warning" storageKey="sending-dns-verify" title="Absender">
              Zuerst „DNS prüfen“, bis die Domain „Verifiziert“ ist.
            </KeynoteHint>
          )}
          <button
            type="button"
            className="btn-primary text-sm w-full sender-setup-submit"
            disabled={!canAddSender || creatingSender || !newSenderEmail.trim()}
            onClick={async () => {
              if (!newSenderEmail.trim()) return
              setCreatingSender(true)
              pushActivity(setActivity, {
                phase: 'loading',
                title: 'Absender wird angelegt…',
                detail: newSenderEmail.trim(),
              })
              try {
                await api.createEmailSender({
                  from_email: newSenderEmail.trim(),
                  from_name: newSenderName.trim(),
                  daily_limit: newSenderLimit,
                })
                setNewSenderEmail('')
                setNewSenderName('')
                pushActivity(setActivity, {
                  phase: 'success',
                  title: 'Account hinzugefügt',
                  detail: 'Im Dropdown oben zwischen Accounts wechseln.',
                })
                onSendersChange()
                onMessage('')
              } catch (e: unknown) {
                pushActivity(setActivity, {
                  phase: 'error',
                  title: 'Account fehlgeschlagen',
                  detail: e instanceof Error ? e.message : 'Fehler',
                })
                onMessage(e instanceof Error ? e.message : 'Fehler')
              } finally {
                setCreatingSender(false)
              }
            }}
          >
            {creatingSender ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                Wird gespeichert…
              </>
            ) : (
              <>
                <Plus className="w-4 h-4" />
                Account hinzufügen
              </>
            )}
          </button>
        </div>
      </div>

      <a
        href="https://resend.com/docs/dashboard/domains/introduction"
        target="_blank"
        rel="noopener noreferrer"
        className="text-xs text-brand-400 hover:underline inline-flex items-center justify-center gap-1"
      >
        Resend: Domain-Dokumentation <ExternalLink className="w-3 h-3" />
      </a>
    </div>
  )
}
