import { useCallback, useEffect, useState } from 'react'
import {
  Ban, Radar, Reply, ShieldAlert, ShieldCheck, Sparkles,
  UserX, AlertTriangle, RefreshCw, Zap,
} from 'lucide-react'
import {
  api,
  OutreachIntelligenceData,
  RecommendationRow,
} from '../lib/api'
import KeynoteHint, { statusHintVariant } from './KeynoteHint'

type Tab = 'active' | 'recommended' | 'rules'

type Props = {
  campaignId: number
  onScanComplete?: () => void
}

function fmtDt(iso?: string | null) {
  if (!iso) return '—'
  try {
    return new Date(iso).toLocaleString('de-DE', {
      day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit',
    })
  } catch {
    return iso
  }
}

function signalLabel(s: string) {
  const m: Record<string, string> = {
    auto_reply: 'Auto-Antwort',
    bounce: 'Bounce',
    do_not_contact: 'Kein Kontakt',
    manual: 'Manuell',
  }
  return m[s] || s
}

function signalBadgeClass(s: string) {
  if (s === 'auto_reply') return 'bg-amber-500/15 text-amber-300 border-amber-500/30'
  if (s === 'bounce') return 'bg-red-500/15 text-red-300 border-red-500/30'
  if (s === 'do_not_contact') return 'bg-slate-500/15 text-slate-300 border-slate-600/40'
  return 'bg-brand-500/15 text-brand-300 border-brand-500/30'
}

export default function OutreachIntelligencePanel({ campaignId, onScanComplete }: Props) {
  const [data, setData] = useState<OutreachIntelligenceData | null>(null)
  const [loading, setLoading] = useState(true)
  const [scanning, setScanning] = useState(false)
  const [applying, setApplying] = useState(false)
  const [tab, setTab] = useState<Tab>('recommended')
  const [msg, setMsg] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const d = await api.getCampaignIntelligence(campaignId)
      setData(d)
    } catch {
      setData(null)
    } finally {
      setLoading(false)
    }
  }, [campaignId])

  useEffect(() => { load() }, [load])

  const runScan = async () => {
    setScanning(true)
    setMsg('')
    try {
      const res = await api.scanCampaignIntelligence(campaignId)
      setMsg(
        `Analyse: ${res.auto_reply_detected} Auto-Replies · ${res.bounce_detected} Bounces · ` +
          `${res.do_not_contact} Kein Kontakt · ${res.recommendations_found ?? 0} Empfehlungen`,
      )
      await load()
      onScanComplete?.()
    } catch (e: unknown) {
      setMsg(e instanceof Error ? e.message : 'Analyse fehlgeschlagen')
    } finally {
      setScanning(false)
    }
  }

  const applyAll = async (leadIds?: number[]) => {
    setApplying(true)
    try {
      const res = await api.applyCampaignRecommendations(campaignId, leadIds)
      setMsg(`${res.applied} Empfehlung(en) übernommen · ${res.skipped} übersprungen`)
      await load()
      onScanComplete?.()
      setTab('active')
    } catch (e: unknown) {
      setMsg(e instanceof Error ? e.message : 'Übernahme fehlgeschlagen')
    } finally {
      setApplying(false)
    }
  }

  const applyOne = (row: RecommendationRow) => applyAll([row.lead_id])

  const s = data?.summary

  if (loading && !data) {
    return (
      <div className="fancy-card p-8 text-center text-slate-500 text-sm">
        Outreach Intelligence wird geladen…
      </div>
    )
  }

  if (!data) {
    return (
      <div className="fancy-card p-8 text-center text-red-400 text-sm">
        Intelligence-Daten nicht verfügbar.
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="keynote-kicker mb-1">
            <Radar className="w-4 h-4" />
            Outreach Intelligence
          </div>
          <h3 className="text-xl font-bold text-white tracking-tight">
            Blacklist &amp; <span className="keynote-accent">Auto-Replies</span>
          </h3>
          <p className="text-sm text-slate-500 mt-1 max-w-xl">
            Automatische Erkennung nach Regeln — Empfehlungen prüfen oder mit einem Klick übernehmen.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className="btn-secondary text-sm flex items-center gap-2"
            disabled={scanning || applying}
            onClick={runScan}
          >
            <RefreshCw className={`w-4 h-4 ${scanning ? 'animate-spin' : ''}`} />
            Analysieren
          </button>
          {(s?.recommended ?? 0) > 0 && (
            <button
              type="button"
              className="btn-primary text-sm flex items-center gap-2"
              disabled={scanning || applying}
              onClick={() => applyAll()}
            >
              <ShieldCheck className="w-4 h-4" />
              {applying ? 'Übernimmt…' : `Alle ${s?.recommended} übernehmen`}
            </button>
          )}
        </div>
      </div>

      {msg && (
        <KeynoteHint variant={statusHintVariant(msg)} onDismiss={() => setMsg('')}>
          {msg}
        </KeynoteHint>
      )}

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {[
          { label: 'Blacklisted', value: s?.blacklisted ?? 0, icon: Ban, tone: 'text-red-300' },
          { label: 'Auto-Replies', value: s?.auto_replies ?? 0, icon: Reply, tone: 'text-amber-300' },
          { label: 'Empfohlen', value: s?.recommended ?? 0, icon: AlertTriangle, tone: 'text-brand-300' },
          { label: 'In Analyse', value: s?.analyzing ?? 0, icon: Radar, tone: 'text-slate-400' },
        ].map(({ label, value, icon: Icon, tone }) => (
          <div key={label} className="fancy-stat">
            <div className="fancy-stat-glow" />
            <Icon className={`w-5 h-5 mb-2 ${tone}`} />
            <p className={`text-2xl font-bold tabular-nums ${tone}`}>{value}</p>
            <p className="text-xs text-slate-500 mt-1">{label}</p>
          </div>
        ))}
      </div>

      <div className="grid lg:grid-cols-2 gap-5">
        {/* Auto-Replies */}
        <div className="fancy-card overflow-hidden border-amber-500/15">
          <div className="px-5 py-4 border-b border-slate-800/80 bg-amber-500/[0.06] flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-amber-500/15 border border-amber-500/25 flex items-center justify-center">
              <Reply className="w-5 h-5 text-amber-400" />
            </div>
            <div>
              <p className="font-semibold text-slate-100">Auto-Replies</p>
              <p className="text-xs text-slate-500">Abwesenheit &amp; automatische Antworten</p>
            </div>
            <span className="ml-auto badge bg-amber-500/20 text-amber-300 tabular-nums">
              {data.auto_replies.length}
            </span>
          </div>
          {data.auto_replies.length === 0 ? (
            <p className="px-5 py-10 text-center text-sm text-slate-500">
              Keine erkannt — „Analysieren“ prüft Fehlermeldungen der Zustellung.
            </p>
          ) : (
            <ul className="divide-y divide-slate-800/50 max-h-80 overflow-y-auto">
              {data.auto_replies.map(row => (
                <li key={row.enrollment_id} className="px-5 py-3.5 hover:bg-amber-500/[0.03]">
                  <div className="flex justify-between gap-3">
                    <div className="min-w-0">
                      <p className="font-medium text-sm truncate">{row.company_name}</p>
                      <p className="text-xs text-slate-500 truncate">{row.email}</p>
                    </div>
                    <span className="text-[10px] text-slate-500 shrink-0">{fmtDt(row.auto_reply_at)}</span>
                  </div>
                  <p className="text-[10px] text-amber-400/80 mt-1">Gesperrt · keine weiteren Mails</p>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Blacklist hub */}
        <div className="fancy-card overflow-hidden border-red-500/10">
          <div className="px-5 py-4 border-b border-slate-800/80 bg-red-500/[0.05] flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-red-500/15 border border-red-500/25 flex items-center justify-center">
              <ShieldAlert className="w-5 h-5 text-red-400" />
            </div>
            <div>
              <p className="font-semibold text-slate-100">Blacklist</p>
              <p className="text-xs text-slate-500">Aktiv · Empfohlen · Regeln</p>
            </div>
          </div>

          <div className="glass-tabs m-4 !w-auto flex-wrap">
            {([
              ['active', 'Aktiv', Ban],
              ['recommended', 'Empfohlen', Sparkles],
              ['rules', 'Regeln', Zap],
            ] as const).map(([key, label, Icon]) => (
              <button
                key={key}
                type="button"
                onClick={() => setTab(key)}
                className={tab === key ? 'glass-tab glass-tab-active text-xs' : 'glass-tab glass-tab-inactive text-xs'}
              >
                <Icon className="w-3.5 h-3.5" />
                {label}
                {key === 'active' && (
                  <span className="opacity-80 tabular-nums">({data.blacklist.length})</span>
                )}
                {key === 'recommended' && (
                  <span className="opacity-80 tabular-nums">({data.recommendations.length})</span>
                )}
              </button>
            ))}
          </div>

          {tab === 'active' && (
            <div className="px-2 pb-2">
              {data.blacklist.length === 0 ? (
                <p className="px-3 py-8 text-center text-sm text-slate-500">Noch niemand gesperrt.</p>
              ) : (
                <ul className="divide-y divide-slate-800/50 max-h-64 overflow-y-auto">
                  {data.blacklist.map(row => (
                    <li key={row.id} className="px-4 py-3">
                      <div className="flex justify-between gap-2">
                        <span className="font-medium text-sm truncate">
                          {row.company_name || row.email}
                        </span>
                        <span className={`text-[10px] px-2 py-0.5 rounded-full border shrink-0 ${signalBadgeClass(row.reason)}`}>
                          {signalLabel(row.reason)}
                        </span>
                      </div>
                      <p className="text-xs text-slate-500 truncate mt-0.5">{row.email}</p>
                      {row.note && (
                        <p className="text-[10px] text-slate-600 mt-1 line-clamp-2">{row.note}</p>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {tab === 'recommended' && (
            <div className="px-2 pb-2">
              {data.recommendations.length === 0 ? (
                <p className="px-3 py-8 text-center text-sm text-slate-500">
                  Keine offenen Empfehlungen — alles erledigt oder noch nicht analysiert.
                </p>
              ) : (
                <ul className="divide-y divide-slate-800/50 max-h-64 overflow-y-auto">
                  {data.recommendations.map(row => (
                    <li key={`${row.lead_id}-${row.signal}`} className="px-4 py-3 hover:bg-brand-500/[0.04]">
                      <div className="flex justify-between gap-2 items-start">
                        <div className="min-w-0">
                          <p className="font-medium text-sm truncate">{row.company_name}</p>
                          <p className="text-xs text-slate-500 truncate">{row.email}</p>
                        </div>
                        <span className={`text-[10px] px-2 py-0.5 rounded-full border shrink-0 ${signalBadgeClass(row.signal)}`}>
                          {signalLabel(row.signal)}
                        </span>
                      </div>
                      {row.note && (
                        <p className="text-[10px] text-slate-600 mt-1 line-clamp-2">{row.note}</p>
                      )}
                      <button
                        type="button"
                        className="mt-2 text-[10px] text-brand-400 hover:text-brand-300 font-medium"
                        disabled={applying}
                        onClick={() => applyOne(row)}
                      >
                        Blacklist übernehmen →
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {tab === 'rules' && (
            <ul className="px-4 pb-4 space-y-3 max-h-72 overflow-y-auto">
              {data.rules.map(rule => (
                <li
                  key={rule.id}
                  className="rounded-xl border border-slate-800/80 bg-slate-950/40 p-4"
                >
                  <div className="flex items-center gap-2 mb-1">
                    {rule.id === 'auto_reply' && <Reply className="w-4 h-4 text-amber-400" />}
                    {rule.id === 'bounce' && <UserX className="w-4 h-4 text-red-400" />}
                    {rule.id === 'do_not_contact' && <Ban className="w-4 h-4 text-slate-400" />}
                    {rule.id === 'manual' && <ShieldCheck className="w-4 h-4 text-brand-400" />}
                    <span className="font-medium text-sm text-slate-200">{rule.title}</span>
                  </div>
                  <p className="text-xs text-slate-500 leading-relaxed">{rule.description}</p>
                  <p className="text-[10px] text-brand-400/90 mt-2 flex items-start gap-1">
                    <Zap className="w-3 h-3 shrink-0 mt-0.5" />
                    {rule.action}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  )
}
