import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Activity, AlertCircle, Calendar, ChevronRight, Cloud, Clock, FolderOpen,
  Handshake, Inbox, Loader2, Mail, MapPin, Send, Sparkles, ScanSearch, Target, Users, Zap, Upload,
} from 'lucide-react'
import { api, isTransientConnectionError, type LeadGroupSummary } from '../../lib/api'
import { notifyApiError, notifySuccess } from '../../lib/notify'
import { isOnboardingComplete } from '../../lib/onboarding'
import { useAuth } from '../enterprise/AuthProvider'
import OnboardingGuide, { OnboardingTourButton } from '../onboarding/OnboardingGuide'
import LeadImportModal from '../LeadImportModal'
import LeadImportReviewModal from '../LeadImportReviewModal'
import type { LeadImportReviewContext } from '../../lib/leadImport'
import type { AgentSession, AppTab, HomeContext, HomeTaskInfo, HomeUpcomingItem, HomeWeather } from '../../lib/homeAgent'
import HomeAgentPanel from './HomeAgentPanel'
import AppAbstractBackdrop from '../AppAbstractBackdrop'
import HomeAbstractAtelier from './HomeAbstractAtelier'

const TASK_ICONS: Record<string, React.ElementType> = {
  activity: Activity,
  handshake: Handshake,
  scan: ScanSearch,
  folder: FolderOpen,
  send: Send,
  upload: Upload,
}

/** Outreach-Import-Karten zuerst, dann Rest */
const JOYSTICK_TASK_ORDER = [
  'campaign_setup',
  'lead_import_upload',
  'discovery_google',
  'lead_group_city',
  'sales_snapshot',
  'pulse_insights',
]

const CATEGORY_LABEL: Record<string, string> = {
  pulse: 'Pulse',
  sales: 'Sales',
  discovery: 'Discover',
  leads: 'Leads',
  outreach: 'Outreach',
}

const QUICK_ACTIONS: { tab: AppTab; label: string; icon: React.ElementType }[] = [
  { tab: 'collect', label: 'Discover', icon: ScanSearch },
  { tab: 'campaigns', label: 'Outreach', icon: Send },
  { tab: 'sales', label: 'Sales', icon: Handshake },
  { tab: 'leads', label: 'Leads', icon: Users },
  { tab: 'jobs', label: 'Pulse', icon: Activity },
]

type Props = {
  onNavigate: (tab: AppTab) => void
}

function LiveClock() {
  const [now, setNow] = useState(new Date())
  useEffect(() => {
    const t = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(t)
  }, [])
  return (
    <div className="home-clock">
      <p className="home-clock-time">
        {now.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
      </p>
      <p className="home-clock-date">
        {now.toLocaleDateString('de-DE', { weekday: 'long', day: 'numeric', month: 'long' })}
      </p>
    </div>
  )
}

function WeatherWidget({ weather, loading }: { weather: HomeWeather | null; loading: boolean }) {
  return (
    <div className="home-weather fancy-card">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">Wetter</p>
          <p className="text-sm text-slate-300 mt-1 flex items-center gap-1">
            <MapPin className="w-3 h-3 text-brand-400/80" />
            {weather?.city ?? '…'}
          </p>
        </div>
        <Cloud className="w-8 h-8 text-brand-400/40" />
      </div>
      {loading ? (
        <Loader2 className="w-5 h-5 animate-spin text-slate-500 mt-4" />
      ) : (
        <p className="mt-3 text-2xl font-bold text-slate-100 tabular-nums">
          {weather?.temperature_c != null ? `${Math.round(weather.temperature_c)}°` : '—'}
          <span className="text-sm font-normal text-slate-500 ml-2">{weather?.weather_label}</span>
        </p>
      )}
    </div>
  )
}

function ContextTile({
  label, value, icon: Icon, accent, onClick,
}: {
  label: string
  value: number
  icon: React.ElementType
  accent?: boolean
  onClick?: () => void
}) {
  const Tag = onClick ? 'button' : 'div'
  return (
    <Tag
      type={onClick ? 'button' : undefined}
      onClick={onClick}
      className={`home-context-tile w-full text-left ${accent ? 'home-context-tile--accent' : ''} ${onClick ? 'hover:border-brand-500/40 cursor-pointer' : ''}`}
    >
      <Icon className="w-3.5 h-3.5 text-brand-400/70 shrink-0" />
      <div className="min-w-0">
        <p className="text-[10px] text-slate-500 truncate">{label}</p>
        <p className="text-lg font-bold tabular-nums text-slate-100">{value.toLocaleString('de-DE')}</p>
      </div>
    </Tag>
  )
}

export default function HomeHub({ onNavigate }: Props) {
  const { user } = useAuth()
  const [context, setContext] = useState<HomeContext | null>(null)
  const [upcoming, setUpcoming] = useState<HomeUpcomingItem[]>([])
  const [weather, setWeather] = useState<HomeWeather | null>(null)
  const [tasks, setTasks] = useState<HomeTaskInfo[]>([])
  const [openaiOk, setOpenaiOk] = useState(false)
  const [session, setSession] = useState<AgentSession | null>(null)
  const [loading, setLoading] = useState(true)
  const [wakingBackend, setWakingBackend] = useState(false)
  const [weatherLoading, setWeatherLoading] = useState(true)
  const [tourOpen, setTourOpen] = useState(() => !isOnboardingComplete(user?.id))
  const [importOpen, setImportOpen] = useState(false)
  const [importGroups, setImportGroups] = useState<LeadGroupSummary[]>([])
  const [importReviewOpen, setImportReviewOpen] = useState(false)
  const [importReviewCtx, setImportReviewCtx] = useState<LeadImportReviewContext | null>(null)

  const sortedTasks = useMemo(() => {
    const rank = new Map(JOYSTICK_TASK_ORDER.map((id, i) => [id, i]))
    return [...tasks].sort((a, b) => (rank.get(a.id) ?? 99) - (rank.get(b.id) ?? 99))
  }, [tasks])

  const load = useCallback(async () => {
    setLoading(true)
    setWakingBackend(false)
    try {
      const [ctx, taskList, w, up] = await Promise.all([
        api.getHomeContext(),
        api.getHomeTasks(),
        api.getHomeWeather('Frankfurt am Main'),
        api.getHomeUpcoming(),
      ])
      setContext(ctx)
      setUpcoming(up.items)
      setTasks(taskList.tasks)
      setOpenaiOk(taskList.openai_configured)
      setWeather(w)
    } catch (e) {
      if (isTransientConnectionError(e)) {
        setWakingBackend(true)
        await new Promise(r => window.setTimeout(r, 12_000))
        try {
          const [ctx, taskList, w, up] = await Promise.all([
            api.getHomeContext(),
            api.getHomeTasks(),
            api.getHomeWeather('Frankfurt am Main'),
            api.getHomeUpcoming(),
          ])
          setContext(ctx)
          setUpcoming(up.items)
          setTasks(taskList.tasks)
          setOpenaiOk(taskList.openai_configured)
          setWeather(w)
          setWakingBackend(false)
          return
        } catch (retryErr) {
          notifyApiError(retryErr, 'Home-Daten konnten nicht geladen werden')
          setWakingBackend(false)
          return
        }
      }
      notifyApiError(e, 'Home-Daten konnten nicht geladen werden')
    } finally {
      setLoading(false)
      setWeatherLoading(false)
    }
  }, [])

  useEffect(() => { void load() }, [load])

  const openLeadImport = useCallback(async () => {
    try {
      setImportGroups(await api.getLeadGroups())
      setImportOpen(true)
      setTourOpen(false)
    } catch (e) {
      notifyApiError(e, 'Ordner konnten nicht geladen werden')
    }
  }, [])

  const startTask = async (taskId: string) => {
    try {
      const s = await api.startHomeAgent(taskId)
      setSession(s)
      setTourOpen(false)
    } catch (e) {
      notifyApiError(e, 'Joystick konnte nicht starten')
    }
  }

  const handleTaskClick = (taskId: string) => {
    if (taskId === 'lead_import_upload') {
      void openLeadImport()
      return
    }
    void startTask(taskId)
  }

  const onSessionUpdate = (s: AgentSession) => {
    setSession(s)
    if (s.status === 'completed' && s.navigate_to) {
      notifySuccess('Task erledigt — wechsle zum passenden Bereich')
      const tab = s.navigate_to as AppTab
      if (['leads', 'collect', 'jobs', 'sales', 'campaigns'].includes(tab)) {
        window.setTimeout(() => {
          onNavigate(tab)
          setSession(null)
          void load()
        }, 1200)
      }
    }
  }

  const hasAlerts = context && (
    context.pipeline_waiting > 0
    || context.unmatched_inbound > 0
    || context.overdue_tasks > 0
  )

  return (
    <AppAbstractBackdrop variant="whisper" className="fancy-fade-in hub-surface home-hub">
      <OnboardingGuide
        open={tourOpen}
        userId={user?.id}
        onClose={() => setTourOpen(false)}
        onNavigate={onNavigate}
        onStartTask={id => void startTask(id)}
      />

      <div className="flex flex-wrap items-start justify-between gap-4 mb-8">
        <div>
          <div className="keynote-kicker">
            <Sparkles className="w-4 h-4" />
            LeadFactory · Home
          </div>
          <h2 className="keynote-title">
            Dein <span className="keynote-accent">Morgen-Check-in</span>
          </h2>
          <p className="keynote-subtitle max-w-xl">
            Live-KPIs, Agenda und KI-Joystick — eine Startseite für alles, was Phase 1 ausmacht.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <OnboardingTourButton onClick={() => setTourOpen(true)} />
          <button type="button" className="btn-secondary text-sm" onClick={() => void load()}>
            Aktualisieren
          </button>
        </div>
      </div>

      {wakingBackend && (
        <div className="mb-6 flex gap-2 items-start text-sm text-amber-200/90 bg-amber-500/10 border border-amber-500/20 rounded-xl px-4 py-3">
          <Loader2 className="w-4 h-4 shrink-0 mt-0.5 animate-spin" />
          <span>
            Backend startet gerade (Server war im Ruhezustand) — Daten werden automatisch geladen.
            Bitte kurz warten, Seite nicht neu laden.
          </span>
        </div>
      )}

      {hasAlerts && context && (
        <div className="home-alerts fancy-card mb-6">
          <p className="text-[10px] uppercase tracking-widest text-amber-400/90 font-semibold mb-3 flex items-center gap-2">
            <AlertCircle className="w-3.5 h-3.5" />
            Heute priorisieren
          </p>
          <div className="flex flex-wrap gap-2">
            {context.pipeline_waiting > 0 && (
              <button type="button" className="home-alert-chip" onClick={() => onNavigate('sales')}>
                <Inbox className="w-4 h-4" />
                {context.pipeline_waiting} Gewartet
                <ChevronRight className="w-3.5 h-3.5 opacity-50" />
              </button>
            )}
            {context.unmatched_inbound > 0 && (
              <button type="button" className="home-alert-chip" onClick={() => onNavigate('campaigns')}>
                <Mail className="w-4 h-4" />
                {context.unmatched_inbound} Unzugeordnet
                <ChevronRight className="w-3.5 h-3.5 opacity-50" />
              </button>
            )}
            {context.overdue_tasks > 0 && (
              <button type="button" className="home-alert-chip home-alert-chip--muted" onClick={() => onNavigate('sales')}>
                <Clock className="w-4 h-4" />
                {context.overdue_tasks} überfällig
                <ChevronRight className="w-3.5 h-3.5 opacity-50" />
              </button>
            )}
          </div>
        </div>
      )}

      <div className="home-quick-row mb-6">
        {QUICK_ACTIONS.map(({ tab, label, icon: Icon }) => (
          <button key={tab} type="button" className="home-quick-chip" onClick={() => onNavigate(tab)}>
            <Icon className="w-4 h-4 text-brand-400" />
            {label}
          </button>
        ))}
      </div>

      <div className="home-grid">
        <div className="home-grid-side space-y-4">
          <div className="home-hero fancy-card">
            <div className="flex items-start justify-between gap-4">
              <LiveClock />
              <div className="p-2.5 rounded-xl bg-brand-500/10 border border-brand-500/20">
                <Zap className="w-6 h-6 text-brand-400" />
              </div>
            </div>
            {openaiOk ? (
              <p className="text-[10px] text-slate-500 mt-4 border-t border-slate-800/60 pt-3">
                KI-Assistent aktiv
              </p>
            ) : (
              <p className="text-[10px] text-slate-500 mt-4 border-t border-slate-800/60 pt-3">
                KI optional — <code className="text-slate-400">OPENAI_API_KEY</code> in backend/.env
              </p>
            )}
          </div>

          <WeatherWidget weather={weather} loading={weatherLoading} />

          {context && !loading && (
            <div className="home-context-grid">
              <ContextTile label="Leads" value={context.leads_total} icon={Users} onClick={() => onNavigate('leads')} />
              <ContextTile label="Mit E-Mail" value={context.leads_with_email} icon={Target} onClick={() => onNavigate('leads')} />
              <ContextTile label="Gewartet" value={context.pipeline_waiting} icon={Inbox} accent onClick={() => onNavigate('sales')} />
              <ContextTile label="Pulse aktiv" value={context.running_jobs} icon={Activity} onClick={() => onNavigate('jobs')} />
              <ContextTile label="Offene Tasks" value={context.open_tasks} icon={Clock} onClick={() => onNavigate('sales')} />
              <ContextTile label="Kampagnen live" value={context.active_campaigns} icon={Send} onClick={() => onNavigate('campaigns')} />
            </div>
          )}

          <div className="fancy-card p-4 home-agenda">
            <p className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold mb-3 flex items-center gap-2">
              <Calendar className="w-3.5 h-3.5 text-brand-400" />
              Agenda (14 Tage)
            </p>
            {upcoming.length === 0 ? (
              <p className="text-xs text-slate-500">Keine geplanten Starts — Joystick oder Outreach-Kalender nutzen.</p>
            ) : (
              <ul className="space-y-2 max-h-[220px] overflow-y-auto">
                {upcoming.map(item => (
                  <li key={`${item.kind}-${item.id}`}>
                    <button
                      type="button"
                      className="home-agenda-item w-full text-left"
                      onClick={() => onNavigate(item.kind === 'campaign' ? 'campaigns' : 'jobs')}
                    >
                      <span className="text-[10px] text-brand-300 tabular-nums block">
                        {new Date(item.scheduled_at).toLocaleString('de-DE', {
                          weekday: 'short',
                          day: '2-digit',
                          month: '2-digit',
                          hour: '2-digit',
                          minute: '2-digit',
                        })}
                      </span>
                      <span className="text-xs font-medium text-slate-200 truncate block">{item.title}</span>
                      <span className="text-[10px] text-slate-500">
                        {item.kind === 'campaign' ? 'Outreach' : 'Discover'} · {item.status}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        <div className="home-grid-main">
          <div className="fancy-card p-5 sm:p-6 home-joystick-card flex flex-col min-h-full">
            <div className="home-joystick-workspace flex flex-col flex-1 min-h-0">
              {!session ? (
                <>
                  <div className="shrink-0">
                    <h3 className="text-sm font-semibold text-slate-200 mb-1 flex items-center gap-2">
                      <Zap className="w-4 h-4 text-brand-400" />
                      KI-Joystick · Playbooks
                    </h3>
                    <p className="text-xs text-slate-500 mb-4">
                      Geführte Aufgaben mit Kalender, Bestätigung und echten Aktionen — 1:1 zu den Tabs in der App.
                    </p>
                  </div>
                  <div className="home-joystick-body flex flex-col flex-1 min-h-0">
                    {loading ? (
                      <div className="flex justify-center py-16 flex-1">
                        <Loader2 className="w-8 h-8 animate-spin text-brand-400" />
                      </div>
                    ) : (
                      <div className="grid sm:grid-cols-2 gap-3 shrink-0">
                        {sortedTasks.map(t => {
                          const Icon = TASK_ICONS[t.icon] ?? Zap
                          const isImport = t.id === 'lead_import_upload'
                          return (
                            <button
                              key={t.id}
                              type="button"
                              className={`home-task-card text-left ${isImport ? 'home-task-card--import' : ''}`}
                              onClick={() => handleTaskClick(t.id)}
                            >
                              <div className="flex items-start gap-3">
                                <div className="p-2 rounded-xl bg-brand-500/10 border border-brand-500/15">
                                  <Icon className="w-4 h-4 text-brand-400" />
                                </div>
                                <div className="min-w-0 flex-1">
                                  <p className="text-[10px] uppercase tracking-wider text-brand-400/70">
                                    {CATEGORY_LABEL[t.category] ?? t.category}
                                  </p>
                                  <p className="text-sm font-semibold text-slate-100">{t.title}</p>
                                  <p className="text-[11px] text-slate-500 mt-1 line-clamp-2">{t.description}</p>
                                  <p className="text-[10px] text-slate-600 mt-2">~{t.estimated_minutes} Min.</p>
                                </div>
                              </div>
                            </button>
                          )
                        })}
                      </div>
                    )}
                  </div>
                </>
              ) : (
                <HomeAgentPanel
                  embedded
                  session={session}
                  openaiConfigured={openaiOk}
                  onUpdate={onSessionUpdate}
                  onClose={() => setSession(null)}
                />
              )}
            </div>
            <HomeAbstractAtelier pinned />
          </div>
        </div>
      </div>

      <LeadImportModal
        open={importOpen}
        onClose={() => setImportOpen(false)}
        groups={importGroups}
        title="Eigene Leads hochladen"
        subtitle="CSV oder Excel — Spalten zuordnen; danach prüft der KI-Assistent Duplikate und Qualität."
        postImportReview
        onJobStarted={() => void load()}
        onReview={ctx => {
          setImportReviewCtx(ctx)
          setImportReviewOpen(true)
        }}
        onMessage={msg => notifySuccess(msg)}
        onSuccess={() => {
          void load()
          onNavigate('leads')
        }}
      />

      <LeadImportReviewModal
        open={importReviewOpen}
        context={importReviewCtx}
        onClose={() => {
          setImportReviewOpen(false)
          setImportReviewCtx(null)
        }}
        onDone={() => {
          void load()
          onNavigate('leads')
        }}
      />
    </AppAbstractBackdrop>
  )
}
