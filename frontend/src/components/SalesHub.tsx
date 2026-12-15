import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Bell, Calendar, Check, CheckCircle2, ChevronLeft, ChevronRight, Circle,
  Clock, GripVertical, Handshake, Inbox, ListTodo, MapPin, Mail, Phone, Plus, Sparkles,
  Target, Trash2, X, AlertTriangle, Building2, Globe,
} from 'lucide-react'
import {
  api, Lead, PipelineLead, PipelineLeadMeta, SalesAppointment, SalesNotification, SalesStats, SalesTask,
} from '../lib/api'
import { notifyApiError } from '../lib/notify'
import AppAbstractBackdrop from './AppAbstractBackdrop'
import SalesLeadDetailPanel from './SalesLeadDetailPanel'
import SalesResolveModal from './SalesResolveModal'
import { targetFromNotification } from '../lib/salesResolve'

type HubView = 'pipeline' | 'tasks' | 'calendar'

const PIPELINE_STAGES = [
  { id: 'waiting', label: 'Gewartet', highlight: true },
  { id: 'qualified', label: 'Qualifiziert' },
  { id: 'contacted', label: 'Im Gespräch' },
  { id: 'converted', label: 'Gewonnen' },
] as const

const PRIORITY_COLORS = {
  low: 'text-slate-400',
  medium: 'text-brand-400',
  high: 'text-red-400',
}

const PRIORITY_LABELS = { low: 'Niedrig', medium: 'Mittel', high: 'Hoch' }

function PageHeader({ kicker, title, subtitle }: { kicker: string; title: React.ReactNode; subtitle?: string }) {
  return (
    <div className="mb-8">
      <div className="keynote-kicker">
        <Sparkles className="w-4 h-4" />
        {kicker}
      </div>
      <h2 className="keynote-title">{title}</h2>
      {subtitle && <p className="keynote-subtitle">{subtitle}</p>}
    </div>
  )
}

function StatCard({ label, value, icon: Icon, accent }: {
  label: string; value: string | number; icon: React.ElementType; accent?: 'warn' | 'success'
}) {
  const accentClass = accent === 'warn' ? 'text-red-400' : accent === 'success' ? 'text-emerald-400' : ''
  return (
    <div
      className="fancy-stat group hover:border-brand-500/30 transition-all duration-300 !p-2.5 sm:!p-3 min-w-0"
      title={label}
    >
      <div className="fancy-stat-glow !w-14 !h-14 !-top-4 !-right-4 group-hover:bg-brand-500/20 transition-colors" />
      <div className="relative flex items-center justify-between gap-1.5 min-w-0">
        <div className="min-w-0 flex-1">
          <p className="text-slate-400 text-[10px] sm:text-[11px] leading-tight truncate">{label}</p>
          <p className={`text-lg sm:text-xl font-bold mt-0.5 tabular-nums tracking-tight ${accentClass}`}>
            {value}
          </p>
        </div>
        <div className="p-1.5 rounded-lg bg-brand-600/15 shrink-0">
          <Icon className="w-3.5 h-3.5 sm:w-4 sm:h-4 text-brand-400" />
        </div>
      </div>
    </div>
  )
}

function ScoreBadge({ score }: { score: number }) {
  const color = score >= 70 ? 'text-emerald-400' : score >= 40 ? 'text-amber-400' : 'text-slate-400'
  return (
    <div className={`flex items-center gap-1 text-xs font-semibold ${color}`}>
      <Target className="w-3 h-3" />
      {score.toFixed(0)}
    </div>
  )
}

function formatPipelineWhen(iso: string): string {
  const d = new Date(iso)
  const now = new Date()
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  const startOfThat = new Date(d.getFullYear(), d.getMonth(), d.getDate())
  const dayDiff = Math.round((startOfToday.getTime() - startOfThat.getTime()) / 86400000)
  if (dayDiff === 0) {
    return d.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' })
  }
  if (dayDiff === 1) return 'gestern'
  if (dayDiff > 1 && dayDiff < 7) return `vor ${dayDiff}d`
  return d.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit' })
}

function PipelineCardMeta({
  lead,
  meta,
  stageId,
}: {
  lead: PipelineLead
  meta?: PipelineLeadMeta
  stageId: string
}) {
  const chips: { key: string; icon: React.ElementType; label: string; tone?: 'warn' | 'accent' | 'ok' }[] = []

  if (meta?.hasEmail) {
    chips.push({ key: 'email', icon: Mail, label: 'E-Mail' })
  }
  if (meta?.hasPhone) {
    chips.push({ key: 'phone', icon: Phone, label: 'Telefon' })
  }
  if (meta?.hasWebsite) {
    chips.push({ key: 'web', icon: Globe, label: 'Website' })
  }
  if (meta && meta.openTasks > 0) {
    chips.push({
      key: 'tasks',
      icon: meta.overdueTasks > 0 ? AlertTriangle : ListTodo,
      label: meta.overdueTasks > 0
        ? `${meta.openTasks} Aufg.${meta.overdueTasks > 1 ? ` · ${meta.overdueTasks} überf.` : ' · überf.'}`
        : `${meta.openTasks} Aufg.`,
      tone: meta.overdueTasks > 0 ? 'warn' : undefined,
    })
  }
  if (meta?.nextAppt) {
    chips.push({
      key: 'appt',
      icon: Calendar,
      label: formatPipelineWhen(meta.nextAppt.starts_at),
      tone: 'accent',
    })
  }
  if (stageId === 'waiting' && lead.last_reply_at) {
    chips.push({
      key: 'reply',
      icon: Inbox,
      label: formatPipelineWhen(lead.last_reply_at),
      tone: 'accent',
    })
  }

  if (chips.length === 0) return null

  return (
    <div className="pipeline-card-meta" role="list" aria-label="Lead-Kurzinfos">
      {chips.map(({ key, icon: Icon, label, tone }) => (
        <span
          key={key}
          role="listitem"
          className={[
            'pipeline-meta-chip',
            tone === 'warn' ? 'pipeline-meta-chip--warn' : '',
            tone === 'accent' ? 'pipeline-meta-chip--accent' : '',
            tone === 'ok' ? 'pipeline-meta-chip--ok' : '',
          ].filter(Boolean).join(' ')}
          title={label}
        >
          <Icon className="w-3 h-3 shrink-0 opacity-70" strokeWidth={1.75} />
          <span className="truncate max-w-[5.5rem]">{label}</span>
        </span>
      ))}
    </div>
  )
}

interface SalesHubProps {
  onSelectLead?: (lead: Lead) => void
}

export default function SalesHub({ onSelectLead }: SalesHubProps) {
  const [view, setView] = useState<HubView>('pipeline')
  const [stats, setStats] = useState<SalesStats | null>(null)
  const [pipeline, setPipeline] = useState<Record<string, PipelineLead[]>>({})
  const [tasks, setTasks] = useState<SalesTask[]>([])
  const [appointments, setAppointments] = useState<SalesAppointment[]>([])
  const [loading, setLoading] = useState(true)
  const [weekOffset, setWeekOffset] = useState(0)
  const [selectedPipelineLead, setSelectedPipelineLead] = useState<PipelineLead | null>(null)
  const [showTaskForm, setShowTaskForm] = useState(false)
  const [showApptForm, setShowApptForm] = useState(false)
  const [notifications, setNotifications] = useState<SalesNotification[]>([])
  const [showNotifs, setShowNotifs] = useState(false)
  const [resolveTarget, setResolveTarget] = useState<import('../lib/salesResolve').SalesResolveTarget | null>(null)
  const [expandedTasks, setExpandedTasks] = useState<Set<number>>(new Set())
  const [dragOverStage, setDragOverStage] = useState<string | null>(null)

  const [taskForm, setTaskForm] = useState({
    lead_id: 0, title: '', due_at: '', priority: 'medium', parent_id: undefined as number | undefined,
  })
  const [apptForm, setApptForm] = useState({
    lead_id: 0, title: '', starts_at: '', ends_at: '', location: '',
  })
  const [leadSearch, setLeadSearch] = useState('')
  const [leadOptions, setLeadOptions] = useState<Lead[]>([])
  const [selectedLeadName, setSelectedLeadName] = useState('')

  const loadNotifications = useCallback(async () => {
    try {
      setNotifications(await api.getSalesNotifications(false))
    } catch {
      setNotifications([])
    }
  }, [])

  const loadAll = useCallback(async () => {
    setLoading(true)
    try {
      const [statsRes, pipelineRes, tasksRes, apptsRes] = await Promise.all([
        api.getSalesStats(),
        api.getPipeline(),
        api.getSalesTasks(),
        api.getAppointments(),
      ])
      setStats(statsRes)
      setPipeline(pipelineRes)
      setTasks(tasksRes)
      setAppointments(apptsRes)
      await loadNotifications()
    } catch (e) {
      notifyApiError(e, 'Sales-Daten konnten nicht geladen werden')
    } finally {
      setLoading(false)
    }
  }, [loadNotifications])

  useEffect(() => { loadAll() }, [loadAll])

  const searchLeads = useCallback(async (q: string) => {
    setLeadSearch(q)
    if (q.length < 2) { setLeadOptions([]); return }
    const res = await api.getLeads({ search: q, page_size: 8, status: 'qualified,contacted,new' })
    setLeadOptions(res.items)
  }, [])

  const weekStart = useMemo(() => {
    const d = new Date()
    d.setDate(d.getDate() - d.getDay() + 1 + weekOffset * 7)
    d.setHours(0, 0, 0, 0)
    return d
  }, [weekOffset])

  const weekDays = useMemo(() =>
    Array.from({ length: 7 }, (_, i) => {
      const d = new Date(weekStart)
      d.setDate(d.getDate() + i)
      return d
    }),
  [weekStart])

  const leadMetaById = useMemo(() => {
    const map = new Map<number, PipelineLeadMeta>()
    const now = new Date()

    const ensure = (leadId: number): PipelineLeadMeta => {
      let m = map.get(leadId)
      if (!m) {
        m = { openTasks: 0, overdueTasks: 0, hasEmail: false, hasPhone: false, hasWebsite: false }
        map.set(leadId, m)
      }
      return m
    }

    for (const t of tasks) {
      if (t.status === 'done' || t.status === 'cancelled') continue
      const m = ensure(t.lead_id)
      m.openTasks += 1
      if (t.due_at && new Date(t.due_at) < now) m.overdueTasks += 1
    }

    for (const a of appointments) {
      if (a.status !== 'scheduled') continue
      const start = new Date(a.starts_at)
      if (start < now) continue
      const m = ensure(a.lead_id)
      if (!m.nextAppt || new Date(m.nextAppt.starts_at) > start) {
        m.nextAppt = a
      }
    }

    for (const list of Object.values(pipeline)) {
      for (const lead of list) {
        const m = ensure(lead.id)
        m.hasEmail = !!(lead.email || lead.contact_email)
        m.hasPhone = !!lead.phone
        m.hasWebsite = !!lead.website
      }
    }

    return map
  }, [tasks, appointments, pipeline])

  const apptsByDay = useMemo(() => {
    const map: Record<string, SalesAppointment[]> = {}
    for (const day of weekDays) {
      map[day.toDateString()] = []
    }
    for (const a of appointments) {
      const d = new Date(a.starts_at)
      const key = d.toDateString()
      if (map[key]) map[key].push(a)
    }
    return map
  }, [appointments, weekDays])

  const handleDragStart = (e: React.DragEvent, lead: PipelineLead) => {
    e.dataTransfer.setData('leadId', String(lead.id))
    e.dataTransfer.setData('fromStage', lead.status)
  }

  const handleDrop = async (e: React.DragEvent, toStage: string) => {
    e.preventDefault()
    setDragOverStage(null)
    const leadId = Number(e.dataTransfer.getData('leadId'))
    const fromStage = e.dataTransfer.getData('fromStage')
    if (!leadId || fromStage === toStage) return
    try {
      await api.updateLead(leadId, { status: toStage })
      await loadAll()
    } catch (err) {
      notifyApiError(err, 'Pipeline-Status konnte nicht geändert werden')
    }
  }

  const toggleTask = async (task: SalesTask) => {
    const newStatus = task.status === 'done' ? 'todo' : 'done'
    await api.updateSalesTask(task.id, { status: newStatus })
    await loadAll()
  }

  const toggleSubtask = async (sub: SalesTask) => {
    const newStatus = sub.status === 'done' ? 'todo' : 'done'
    await api.updateSalesTask(sub.id, { status: newStatus })
    await loadAll()
  }

  const createTask = async () => {
    if (!taskForm.lead_id || !taskForm.title.trim()) return
    await api.createSalesTask({
      lead_id: taskForm.lead_id,
      title: taskForm.title.trim(),
      due_at: taskForm.due_at || undefined,
      priority: taskForm.priority,
      parent_id: taskForm.parent_id,
    })
    setShowTaskForm(false)
    setTaskForm({ lead_id: 0, title: '', due_at: '', priority: 'medium', parent_id: undefined })
    setLeadSearch('')
    setSelectedLeadName('')
    await loadAll()
  }

  const createAppt = async () => {
    if (!apptForm.lead_id || !apptForm.title.trim() || !apptForm.starts_at) return
    await api.createAppointment({
      lead_id: apptForm.lead_id,
      title: apptForm.title.trim(),
      starts_at: new Date(apptForm.starts_at).toISOString(),
      ends_at: apptForm.ends_at ? new Date(apptForm.ends_at).toISOString() : undefined,
      location: apptForm.location || undefined,
    })
    setShowApptForm(false)
    setApptForm({ lead_id: 0, title: '', starts_at: '', ends_at: '', location: '' })
    setLeadSearch('')
    setSelectedLeadName('')
    await loadAll()
  }

  const addSubtask = async (parentId: number, leadId: number, title: string) => {
    if (!title.trim()) return
    await api.createSalesTask({ lead_id: leadId, parent_id: parentId, title: title.trim() })
    setExpandedTasks(prev => new Set(prev).add(parentId))
    await loadAll()
  }

  const openCount = notifications.filter(n => !(n.resolved ?? false)).length

  const openResolveFromNotification = (n: SalesNotification) => {
    if (n.kind === 'campaign_reply' && n.lead_id) {
      setShowNotifs(false)
      void openLeadById(n.lead_id)
      return
    }
    if (n.resolved ?? false) {
      if (n.lead_id) void openLeadById(n.lead_id)
      return
    }
    setShowNotifs(false)
    setResolveTarget(targetFromNotification(n))
  }

  const openLeadById = async (leadId: number) => {
    const grouped = Object.values(pipeline).flat()
    const pl = grouped.find(l => l.id === leadId)
    if (pl) {
      setSelectedPipelineLead(pl)
      return
    }
    try {
      const lead = await api.getLead(leadId)
      setSelectedPipelineLead({
        id: lead.id,
        company_name: lead.company_name,
        contact_name: lead.contact_name,
        email: lead.email,
        phone: lead.phone,
        city: lead.city,
        lead_score: lead.lead_score,
        status: lead.status,
        industry: lead.industry,
      })
    } catch { /* ignore */ }
  }

  const isOverdue = (due?: string) => due && new Date(due) < new Date() && new Date(due).toDateString() !== new Date().toDateString()

  return (
    <AppAbstractBackdrop variant="whisper" className="fancy-fade-in hub-surface sales-hub">
      <PageHeader
        kicker="LeadFactory DE · Sales Hub"
        title={<>Dein <span className="keynote-accent">Vertrieb</span></>}
        subtitle="Pipeline, Aufgaben und Termine — intelligent verknüpft mit deinen Leads"
      />

      {stats && (
        <div className="overflow-x-auto mb-4 -mx-1 px-1 scrollbar-thin">
        <div className="grid grid-cols-5 gap-1.5 sm:gap-2 min-w-[28rem] sm:min-w-0">
          <StatCard label="Offene Aufgaben" value={stats.open_tasks} icon={ListTodo} />
          <StatCard label="Überfällig" value={stats.overdue_tasks} icon={AlertTriangle}
            accent={stats.overdue_tasks > 0 ? 'warn' : undefined} />
          <StatCard label="Termine heute" value={stats.today_appointments} icon={Calendar}
            accent={stats.today_appointments > 0 ? 'success' : undefined} />
          <StatCard
            label="Gewartet"
            value={stats.pipeline_waiting ?? 0}
            icon={Inbox}
            accent={stats.pipeline_waiting > 0 ? 'warn' : undefined}
          />
          <StatCard label="In Pipeline" value={stats.pipeline_qualified + stats.pipeline_contacted} icon={Handshake} />
        </div>
        </div>
      )}

      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
        <nav className="glass-tabs" aria-label="Sales Hub Ansichten">
          {([
            { id: 'pipeline' as const, label: 'Pipeline', icon: Handshake },
            { id: 'tasks' as const, label: 'Aufgaben', icon: ListTodo },
            { id: 'calendar' as const, label: 'Termine', icon: Calendar },
          ]).map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setView(id)}
              className={`glass-tab ${view === id ? 'glass-tab-active' : 'glass-tab-inactive'}`}
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{label}</span>
            </button>
          ))}
        </nav>

        <div className="flex gap-2 items-center">
          <div className="relative">
            <button
              type="button"
              onClick={() => setShowNotifs(v => !v)}
              className="btn-secondary text-sm flex items-center gap-2 relative"
              aria-label="Benachrichtigungen"
            >
              <Bell className="w-4 h-4" />
              {openCount > 0 && (
                <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-brand-500 text-[10px] font-bold text-white flex items-center justify-center">
                  {openCount > 9 ? '9+' : openCount}
                </span>
              )}
            </button>
            {showNotifs && (
              <div className="sales-notif-panel">
                <div className="flex items-center justify-between px-2 py-2 mb-1">
                  <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Termine & Aufgaben</span>
                  {openCount > 0 && (
                    <span className="text-[10px] text-slate-600">{openCount} offen</span>
                  )}
                </div>
                {notifications.length === 0 ? (
                  <p className="text-xs text-slate-600 px-3 py-6 text-center">Keine Meldungen</p>
                ) : notifications.slice(0, 20).map(n => (
                  <div
                    key={n.id}
                    className={`sales-notif-row ${!(n.resolved ?? false) ? 'sales-notif-unread' : 'sales-notif-resolved'}`}
                  >
                    <button
                      type="button"
                      className="sales-notif-item flex-1 min-w-0 border-0 bg-transparent p-3"
                      onClick={() => openResolveFromNotification(n)}
                    >
                      <p className={`text-sm font-medium ${(n.resolved ?? false) ? 'text-slate-500 line-through' : 'text-slate-200'}`}>
                        {n.title}
                      </p>
                      {n.body && <p className="text-xs text-slate-500 mt-0.5 line-clamp-2">{n.body}</p>}
                      <p className="text-[10px] text-slate-600 mt-1">
                        {new Date(n.created_at).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' })}
                      </p>
                    </button>
                    <button
                      type="button"
                      aria-label={(n.resolved ?? false) ? 'Erledigt' : 'Erledigen'}
                      disabled={n.resolved ?? false}
                      onClick={e => {
                        e.stopPropagation()
                        openResolveFromNotification(n)
                      }}
                      className={`shrink-0 w-10 h-full flex items-center justify-center border-l border-slate-800/60 transition-colors ${
                        (n.resolved ?? false)
                          ? 'text-emerald-400 cursor-default'
                          : 'text-slate-500 hover:text-brand-300 hover:bg-brand-500/10'
                      }`}
                    >
                      <Check className="w-4 h-4" strokeWidth={(n.resolved ?? false) ? 2.5 : 2} />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
          {view === 'tasks' && (
            <button type="button" onClick={() => setShowTaskForm(true)} className="btn-primary text-sm flex items-center gap-2">
              <Plus className="w-4 h-4" /> Aufgabe
            </button>
          )}
          {view === 'calendar' && (
            <button type="button" onClick={() => setShowApptForm(true)} className="btn-primary text-sm flex items-center gap-2">
              <Plus className="w-4 h-4" /> Termin
            </button>
          )}
          <button type="button" onClick={loadAll} className="btn-secondary text-sm flex items-center gap-2">
            <Clock className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* PIPELINE */}
      {view === 'pipeline' && (
        <div className="pipeline-board">
          {PIPELINE_STAGES.map(stage => {
            const cards = pipeline[stage.id] || []
            return (
              <div
                key={stage.id}
                className={[
                  'pipeline-column',
                  stage.id === 'waiting' ? 'pipeline-column-waiting' : '',
                  dragOverStage === stage.id ? 'pipeline-column-drop' : '',
                ].filter(Boolean).join(' ')}
                onDragOver={e => { e.preventDefault(); setDragOverStage(stage.id) }}
                onDragLeave={() => setDragOverStage(null)}
                onDrop={e => handleDrop(e, stage.id)}
              >
                <div className="pipeline-column-header">
                  <span className="font-semibold text-sm flex items-center gap-1.5">
                    {stage.id === 'waiting' && <Inbox className="w-3.5 h-3.5 text-brand-400/90" />}
                    {stage.label}
                  </span>
                  <span className="pipeline-count">{cards.length}</span>
                </div>
                <div className="pipeline-cards">
                  {cards.map(lead => (
                    <div
                      key={lead.id}
                      draggable
                      onDragStart={e => handleDragStart(e, lead)}
                      onClick={() => setSelectedPipelineLead(lead)}
                      className="pipeline-card fancy-card-hover cursor-grab active:cursor-grabbing"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <GripVertical className="w-3.5 h-3.5 text-slate-600 shrink-0 mt-0.5" />
                        <div className="flex-1 min-w-0">
                          <p className="font-medium text-sm truncate">{lead.company_name}</p>
                          {lead.contact_name && (
                            <p className="text-xs text-slate-500 truncate mt-0.5">{lead.contact_name}</p>
                          )}
                          {lead.city && (
                            <p className="text-xs text-slate-600 flex items-center gap-1 mt-1">
                              <MapPin className="w-3 h-3" /> {lead.city}
                            </p>
                          )}
                        </div>
                        <ScoreBadge score={lead.lead_score} />
                      </div>
                      {lead.last_reply_preview && (
                        <p className="mt-2 text-[11px] text-brand-200/75 leading-snug line-clamp-2 flex gap-1">
                          <Mail className="w-3 h-3 shrink-0 mt-0.5 opacity-70" />
                          {lead.last_reply_preview}
                        </p>
                      )}
                      {lead.industry && (
                        <span className="inline-block mt-2 text-[10px] px-2 py-0.5 rounded-full bg-slate-800/80 text-slate-400">
                          {lead.industry}
                        </span>
                      )}
                      <PipelineCardMeta
                        lead={lead}
                        meta={leadMetaById.get(lead.id)}
                        stageId={stage.id}
                      />
                    </div>
                  ))}
                  {cards.length === 0 && (
                    <div className="pipeline-empty">
                      <Circle className="w-8 h-8 opacity-20" />
                      <p className="text-xs text-slate-600 mt-2">Leads hierher ziehen</p>
                    </div>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      )}

      {/* TASKS */}
      {view === 'tasks' && (
        <div className="fancy-table-wrap">
          <div className="divide-y divide-slate-800/40">
            {tasks.length === 0 && !loading && (
              <div className="px-6 py-16 text-center text-slate-500">
                <ListTodo className="w-12 h-12 mx-auto mb-4 opacity-20" />
                <p>Noch keine Aufgaben</p>
                <button type="button" onClick={() => setShowTaskForm(true)} className="btn-primary mt-4 text-sm inline-flex items-center gap-2">
                  <Plus className="w-4 h-4" /> Erste Aufgabe erstellen
                </button>
              </div>
            )}
            {tasks.map(task => (
              <div key={task.id} className="px-5 py-4 hover:bg-brand-500/5 transition-colors">
                <div className="flex items-start gap-3">
                  <button
                    type="button"
                    onClick={() => toggleTask(task)}
                    className={`mt-0.5 shrink-0 w-5 h-5 rounded-md border flex items-center justify-center transition-all ${
                      task.status === 'done'
                        ? 'bg-emerald-500/20 border-emerald-500/50 text-emerald-400'
                        : 'border-slate-600 hover:border-brand-500/50'
                    }`}
                  >
                    {task.status === 'done' && <Check className="w-3 h-3" />}
                  </button>
                  <div className="flex-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className={`font-medium ${task.status === 'done' ? 'line-through text-slate-500' : ''}`}>
                        {task.title}
                      </span>
                      <span className={`text-[10px] font-medium uppercase ${PRIORITY_COLORS[task.priority]}`}>
                        {PRIORITY_LABELS[task.priority]}
                      </span>
                      {task.due_at && (
                        <span className={`text-xs flex items-center gap-1 ${isOverdue(task.due_at) && task.status !== 'done' ? 'text-red-400' : 'text-slate-500'}`}>
                          <Clock className="w-3 h-3" />
                          {new Date(task.due_at).toLocaleDateString('de-DE', { day: '2-digit', month: 'short' })}
                        </span>
                      )}
                    </div>
                    {task.lead_company_name && (
                      <p className="text-xs text-brand-400/80 mt-1 flex items-center gap-1">
                        <Building2 className="w-3 h-3" /> {task.lead_company_name}
                      </p>
                    )}
                    {task.subtasks.length > 0 && (
                      <button
                        type="button"
                        onClick={() => setExpandedTasks(prev => {
                          const next = new Set(prev)
                          if (next.has(task.id)) next.delete(task.id)
                          else next.add(task.id)
                          return next
                        })}
                        className="text-xs text-slate-500 mt-2 hover:text-brand-400"
                      >
                        {expandedTasks.has(task.id) ? '▼' : '▶'} {task.subtasks.filter(s => s.status === 'done').length}/{task.subtasks.length} Unteraufgaben
                      </button>
                    )}
                    {expandedTasks.has(task.id) && task.subtasks.length > 0 && (
                      <div className="mt-3 ml-2 space-y-2 border-l-2 border-slate-800 pl-4">
                        {task.subtasks.map(sub => (
                          <div key={sub.id} className="flex items-center gap-2">
                            <button
                              type="button"
                              onClick={() => toggleSubtask(sub)}
                              className={`shrink-0 w-4 h-4 rounded border flex items-center justify-center ${
                                sub.status === 'done' ? 'bg-emerald-500/20 border-emerald-500/50' : 'border-slate-600'
                              }`}
                            >
                              {sub.status === 'done' && <Check className="w-2.5 h-2.5 text-emerald-400" />}
                            </button>
                            <span className={`text-sm ${sub.status === 'done' ? 'line-through text-slate-500' : 'text-slate-300'}`}>
                              {sub.title}
                            </span>
                          </div>
                        ))}
                        <SubtaskInput onAdd={title => addSubtask(task.id, task.lead_id, title)} />
                      </div>
                    )}
                    {task.subtasks.length === 0 && (
                      <SubtaskInput onAdd={title => addSubtask(task.id, task.lead_id, title)} compact />
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={async () => { await api.deleteSalesTask(task.id); await loadAll() }}
                    className="p-1.5 rounded-lg text-slate-600 hover:text-red-400 hover:bg-red-500/10"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* CALENDAR */}
      {view === 'calendar' && (
        <div className="fancy-card overflow-hidden">
          <div className="flex items-center justify-between px-5 py-4 border-b border-slate-800/80">
            <button type="button" onClick={() => setWeekOffset(w => w - 1)} className="btn-secondary p-2">
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="text-sm font-medium">
              {weekDays[0].toLocaleDateString('de-DE', { day: 'numeric', month: 'long' })}
              {' – '}
              {weekDays[6].toLocaleDateString('de-DE', { day: 'numeric', month: 'long', year: 'numeric' })}
            </span>
            <button type="button" onClick={() => setWeekOffset(w => w + 1)} className="btn-secondary p-2">
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
          <div className="grid grid-cols-7 divide-x divide-slate-800/60 min-h-[320px]">
            {weekDays.map(day => {
              const isToday = day.toDateString() === new Date().toDateString()
              const dayAppts = apptsByDay[day.toDateString()] || []
              return (
                <div key={day.toISOString()} className={`p-3 ${isToday ? 'bg-brand-500/5' : ''}`}>
                  <div className={`text-center mb-3 ${isToday ? 'text-brand-400' : 'text-slate-500'}`}>
                    <p className="text-[10px] uppercase tracking-wider">
                      {day.toLocaleDateString('de-DE', { weekday: 'short' })}
                    </p>
                    <p className={`text-lg font-bold ${isToday ? 'text-brand-300' : 'text-slate-300'}`}>
                      {day.getDate()}
                    </p>
                  </div>
                  <div className="space-y-2">
                    {dayAppts.map(a => (
                      <div key={a.id} className="sales-appt-chip">
                        <p className="text-[10px] font-medium text-brand-300">
                          {new Date(a.starts_at).toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' })}
                        </p>
                        <p className="text-xs font-medium truncate">{a.title}</p>
                        <p className="text-[10px] text-slate-500 truncate">{a.lead_company_name}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )
            })}
          </div>
          {appointments.length === 0 && !loading && (
            <div className="px-6 py-8 text-center text-slate-500 border-t border-slate-800/60">
              <Calendar className="w-10 h-10 mx-auto mb-3 opacity-20" />
              <p className="text-sm">Keine Termine geplant</p>
            </div>
          )}
        </div>
      )}

      {/* Pipeline Lead Slide-over */}
      {resolveTarget && !resolveTarget.done && (
        <SalesResolveModal
          target={resolveTarget}
          onClose={() => setResolveTarget(null)}
          onResolved={async () => {
            await loadNotifications()
            await loadAll()
          }}
        />
      )}

      {selectedPipelineLead && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex justify-end" onClick={() => setSelectedPipelineLead(null)}>
          <SalesLeadDetailPanel
            key={selectedPipelineLead.id}
            lead={selectedPipelineLead}
            onClose={() => setSelectedPipelineLead(null)}
            onRefresh={loadAll}
            onOpenFullProfile={lead => {
              onSelectLead?.(lead)
            }}
            onStageChange={async status => {
              await api.updateLead(selectedPipelineLead.id, { status })
              await loadAll()
              if (status === 'rejected') {
                setSelectedPipelineLead(null)
              } else if (status === 'converted') {
                setSelectedPipelineLead({ ...selectedPipelineLead, status })
                window.setTimeout(() => setSelectedPipelineLead(null), 3000)
              } else {
                setSelectedPipelineLead({ ...selectedPipelineLead, status })
              }
            }}
          />
        </div>
      )}

      {/* Task Form Modal */}
      {showTaskForm && (
        <FormModal title="Neue Aufgabe" onClose={() => setShowTaskForm(false)}>
          <LeadPicker
            leadSearch={leadSearch}
            leadOptions={leadOptions}
            selectedId={taskForm.lead_id}
            selectedName={selectedLeadName}
            onSearch={searchLeads}
            onSelect={(id, name) => {
              setTaskForm(f => ({ ...f, lead_id: id }))
              setSelectedLeadName(name)
              setLeadSearch(name)
            }}
          />
          <input
            className="input mt-4"
            placeholder="Aufgabentitel"
            value={taskForm.title}
            onChange={e => setTaskForm(f => ({ ...f, title: e.target.value }))}
          />
          <input
            type="datetime-local"
            className="input mt-3"
            value={taskForm.due_at}
            onChange={e => setTaskForm(f => ({ ...f, due_at: e.target.value }))}
          />
          <select
            className="input mt-3"
            value={taskForm.priority}
            onChange={e => setTaskForm(f => ({ ...f, priority: e.target.value }))}
          >
            <option value="low">Niedrig</option>
            <option value="medium">Mittel</option>
            <option value="high">Hoch</option>
          </select>
          <button type="button" onClick={createTask} className="btn-primary w-full mt-5">Erstellen</button>
        </FormModal>
      )}

      {/* Appointment Form Modal */}
      {showApptForm && (
        <FormModal title="Neuer Termin" onClose={() => setShowApptForm(false)}>
          <LeadPicker
            leadSearch={leadSearch}
            leadOptions={leadOptions}
            selectedId={apptForm.lead_id}
            selectedName={selectedLeadName}
            onSearch={searchLeads}
            onSelect={(id, name) => {
              setApptForm(f => ({ ...f, lead_id: id }))
              setSelectedLeadName(name)
              setLeadSearch(name)
            }}
          />
          <input
            className="input mt-4"
            placeholder="Titel (z.B. Erstgespräch)"
            value={apptForm.title}
            onChange={e => setApptForm(f => ({ ...f, title: e.target.value }))}
          />
          <input
            type="datetime-local"
            className="input mt-3"
            value={apptForm.starts_at}
            onChange={e => setApptForm(f => ({ ...f, starts_at: e.target.value }))}
          />
          <input
            type="datetime-local"
            className="input mt-3"
            placeholder="Ende (optional)"
            value={apptForm.ends_at}
            onChange={e => setApptForm(f => ({ ...f, ends_at: e.target.value }))}
          />
          <input
            className="input mt-3"
            placeholder="Ort (optional)"
            value={apptForm.location}
            onChange={e => setApptForm(f => ({ ...f, location: e.target.value }))}
          />
          <button type="button" onClick={createAppt} className="btn-primary w-full mt-5">Termin speichern</button>
        </FormModal>
      )}
    </AppAbstractBackdrop>
  )
}

function SubtaskInput({ onAdd, compact }: { onAdd: (title: string) => void; compact?: boolean }) {
  const [value, setValue] = useState('')
  const [open, setOpen] = useState(!compact)

  if (!open) {
    return (
      <button type="button" onClick={() => setOpen(true)} className="text-xs text-slate-600 hover:text-brand-400 mt-2 flex items-center gap-1">
        <Plus className="w-3 h-3" /> Unteraufgabe
      </button>
    )
  }

  return (
    <div className="flex gap-2 mt-2">
      <input
        className="input text-xs py-1.5 flex-1"
        placeholder="Unteraufgabe…"
        value={value}
        onChange={e => setValue(e.target.value)}
        onKeyDown={e => {
          if (e.key === 'Enter' && value.trim()) {
            onAdd(value)
            setValue('')
          }
        }}
      />
      <button
        type="button"
        onClick={() => { if (value.trim()) { onAdd(value); setValue('') } }}
        className="btn-secondary text-xs px-3"
      >
        +
      </button>
    </div>
  )
}

function LeadPicker({ leadSearch, leadOptions, selectedId, selectedName, onSearch, onSelect }: {
  leadSearch: string
  leadOptions: Lead[]
  selectedId: number
  selectedName?: string
  onSearch: (q: string) => void
  onSelect: (id: number, name: string) => void
}) {
  return (
    <div>
      <label className="text-xs text-slate-500 mb-1 block">Lead zuweisen</label>
      <input
        className="input"
        placeholder="Firma suchen…"
        value={leadSearch}
        onChange={e => onSearch(e.target.value)}
      />
      {selectedId > 0 && selectedName && (
        <p className="text-xs text-brand-400 mt-2 flex items-center gap-1">
          <CheckCircle2 className="w-3.5 h-3.5" /> {selectedName}
        </p>
      )}
      {leadOptions.length > 0 && !(selectedId > 0 && selectedName) && (
        <div className="mt-2 rounded-xl border border-slate-800 overflow-hidden max-h-40 overflow-y-auto">
          {leadOptions.map(l => (
            <button
              key={l.id}
              type="button"
              onClick={() => onSelect(l.id, l.company_name)}
              className="w-full px-3 py-2 text-left text-sm hover:bg-brand-500/10 border-b border-slate-800/50 last:border-0"
            >
              {l.company_name}
              {l.city && <span className="text-slate-500 text-xs ml-2">{l.city}</span>}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

function FormModal({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  return (
    <div className="fixed inset-0 bg-black/70 backdrop-blur-md z-50 flex items-center justify-center p-4" onClick={onClose}>
      <div className="fancy-modal fancy-fade-in max-w-md" onClick={e => e.stopPropagation()}>
        <div className="flex items-center justify-between mb-5">
          <h3 className="text-lg font-bold">{title}</h3>
          <button type="button" onClick={onClose} className="p-2 rounded-xl hover:bg-slate-800/80 text-slate-500">
            <X className="w-5 h-5" />
          </button>
        </div>
        {children}
      </div>
    </div>
  )
}
