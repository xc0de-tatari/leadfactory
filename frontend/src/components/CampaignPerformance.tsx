import { useCallback, useEffect, useState, type ComponentType } from 'react'
import {
  Activity, BarChart3, CalendarClock, MailCheck, Pause, Pencil, Sparkles,
} from 'lucide-react'
import { api, CampaignPerformanceData } from '../lib/api'
import OutreachIntelligencePanel from './OutreachIntelligencePanel'
import KeynoteHint from './KeynoteHint'

type Props = {
  campaignId: number
  onBack: () => void
  onEdit: () => void
}

function fmtDt(iso?: string | null) {
  if (!iso) return '—'
  try {
    return new Date(iso).toLocaleString('de-DE', {
      day: '2-digit', month: '2-digit', year: '2-digit',
      hour: '2-digit', minute: '2-digit',
    })
  } catch {
    return iso
  }
}

function scoreColor(score: number) {
  if (score >= 70) return 'text-emerald-300'
  if (score >= 40) return 'text-amber-300'
  return 'text-slate-400'
}

export default function CampaignPerformance({ campaignId, onBack, onEdit }: Props) {
  const [data, setData] = useState<CampaignPerformanceData | null>(null)
  const [loading, setLoading] = useState(true)
  const [scanning, setScanning] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const p = await api.getCampaignPerformance(campaignId, false)
      setData(p)
    } catch {
      setData(null)
    } finally {
      setLoading(false)
    }
  }, [campaignId])

  useEffect(() => { load() }, [load])

  const stopAll = async () => {
    setScanning(true)
    try {
      const res = await api.pauseCampaign(campaignId)
      await load()
      alert(
        `Kampagne gestoppt.\n${res.cancelled} geplante E-Mail(s) wurden abgebrochen.\nBereits versendete Mails bleiben in der Historie.`,
      )
    } catch (e: unknown) {
      alert(e instanceof Error ? e.message : 'Stoppen fehlgeschlagen — Backend läuft?')
    } finally {
      setScanning(false)
    }
  }

  const s = data?.summary

  return (
    <div className="fancy-fade-in space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button type="button" className="text-sm text-slate-400 hover:text-slate-200" onClick={onBack}>
          ← Kampagnen
        </button>
        <div className="flex flex-wrap gap-2">
          {((s?.pending ?? 0) > 0 || data?.status === 'active') && (
            <button
              type="button"
              className="btn-primary text-sm flex items-center gap-2 !bg-red-600/90 hover:!bg-red-600 border-red-500/50"
              disabled={scanning || loading}
              onClick={stopAll}
            >
              <Pause className="w-4 h-4" />
              {scanning
                ? 'Stoppt…'
                : (s?.pending ?? 0) > 0
                  ? `Alles stoppen (${s?.pending} geplant)`
                  : 'Kampagne stoppen'}
            </button>
          )}
          <button type="button" className="btn-secondary text-sm flex items-center gap-2" onClick={onEdit}>
            <Pencil className="w-3.5 h-3.5" strokeWidth={1.75} />
            Bearbeiten
          </button>
        </div>
      </div>

      {loading && !data ? (
        <p className="text-slate-500 text-sm">Performance wird geladen…</p>
      ) : !data ? (
        <p className="text-red-400 text-sm">Performance konnte nicht geladen werden.</p>
      ) : (
        <>
          <div>
            <div className="keynote-kicker mb-2">
              <BarChart3 className="w-4 h-4" />
              Performance
            </div>
            <h2 className="keynote-title truncate">{data.campaign_name}</h2>
            <p className="keynote-subtitle mt-1">
              „Gesendet“ = tatsächlich über Resend verschickt (Outbox-Status). Vorschau und Betreff-Tests zählen nicht.
            </p>
            {(s?.enrolled ?? 0) > 5 && (s?.sent ?? 0) > 1 && (
              <KeynoteHint
                variant="warning"
                storageKey={`perf-mass-send-${campaignId}`}
                title="Hinweis"
                className="mt-3"
              >
                Es wurden viele Leads eingeschrieben — vermutlich war „Alle Leads“ aktiv.
                „Alles stoppen“ pausiert weitere Sends.
              </KeynoteHint>
            )}
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3">
            {[
              { label: 'Open-Score Ø', value: `${s?.avg_open_score ?? 0}`, icon: Sparkles, accent: true },
              { label: 'Eingeschrieben', value: s?.enrolled ?? 0, icon: Activity },
              { label: 'Tatsächlich gesendet', value: s?.sent ?? 0, icon: MailCheck },
              { label: 'Geplant', value: s?.pending ?? 0, icon: CalendarClock },
            ].map(({ label, value, icon: Icon, accent }) => (
              <div key={label} className="fancy-card p-4">
                <Icon className={`w-4 h-4 mb-2 ${accent ? 'text-brand-400' : 'text-slate-500'}`} />
                <p className={`text-2xl font-semibold tabular-nums ${accent ? scoreColor(Number(value)) : ''}`}>
                  {value}
                </p>
                <p className="text-xs text-slate-500 mt-1">{label}</p>
              </div>
            ))}
          </div>

          <div className="grid md:grid-cols-3 gap-3 text-xs text-slate-500">
            <span>Aktiv: {s?.active_enrollments ?? 0}</span>
            <span>Abgeschlossen: {s?.completed ?? 0}</span>
            <span>Fehlgeschlagen: {s?.failed ?? 0} · Abgebrochen: {s?.cancelled ?? 0}</span>
          </div>

          <Section
            title="Tatsächlich versendet (Resend)"
            icon={MailCheck}
            empty="Noch keine Mails versendet."
            count={data.sent.length}
          >
            <OutboxTable rows={data.sent} />
          </Section>

          <Section
            title="Geplant / Warteschlange"
            icon={CalendarClock}
            empty="Keine ausstehenden Mails."
            count={data.planned.length}
          >
            <OutboxTable rows={data.planned} showScheduled />
          </Section>

          <OutreachIntelligencePanel campaignId={campaignId} onScanComplete={load} />

          {data.enrollments_sample.length > 0 && (
            <Section
              title="Top Open-Scores"
              icon={Sparkles}
              empty=""
              count={data.enrollments_sample.length}
            >
              <ul className="divide-y divide-slate-800/60">
                {data.enrollments_sample.map(row => (
                  <li key={row.enrollment_id} className="px-5 py-3 flex justify-between text-sm">
                    <span className="truncate">{row.company_name}</span>
                    <span className={`font-semibold tabular-nums ${scoreColor(row.open_score)}`}>
                      {row.open_score}
                    </span>
                  </li>
                ))}
              </ul>
            </Section>
          )}
        </>
      )}
    </div>
  )
}

function Section({
  title, icon: Icon, empty, count, children,
}: {
  title: string
  icon: ComponentType<{ className?: string }>
  empty: string
  count: number
  children: import('react').ReactNode
}) {
  return (
    <div className="fancy-card overflow-hidden">
      <div className="px-5 py-4 border-b border-slate-800/80 flex items-center gap-2">
        <Icon className="w-4 h-4 text-brand-400" />
        <span className="font-semibold">{title}</span>
        <span className="text-xs text-slate-500 ml-auto">{count}</span>
      </div>
      {count === 0 ? (
        <p className="px-5 py-8 text-center text-slate-500 text-sm">{empty}</p>
      ) : (
        children
      )}
    </div>
  )
}

function OutboxTable({
  rows,
  showScheduled,
}: {
  rows: CampaignPerformanceData['sent']
  showScheduled?: boolean
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-xs text-slate-500 border-b border-slate-800/60">
            <th className="px-5 py-2 font-medium">Unternehmen</th>
            <th className="px-3 py-2 font-medium">Runde</th>
            <th className="px-3 py-2 font-medium">Betreff</th>
            <th className="px-3 py-2 font-medium">Status</th>
            <th className="px-5 py-2 font-medium text-right">
              {showScheduled ? 'Geplant' : 'Gesendet'}
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800/40">
          {rows.map(r => (
            <tr key={r.id} className="hover:bg-brand-500/5">
              <td className="px-5 py-2.5">
                <p className="font-medium truncate max-w-[180px]">{r.company_name}</p>
                <p className="text-xs text-slate-500 truncate max-w-[180px]">{r.to_email}</p>
              </td>
              <td className="px-3 py-2.5 text-slate-400">{r.step_order}</td>
              <td className="px-3 py-2.5 text-slate-300 truncate max-w-[200px]">{r.subject}</td>
              <td className="px-3 py-2.5 capitalize text-xs">{r.status}</td>
              <td className="px-5 py-2.5 text-right text-xs text-slate-500 whitespace-nowrap">
                {fmtDt(showScheduled ? r.scheduled_at : (r.sent_at || r.scheduled_at))}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
