import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  Calendar, Check, ChevronDown, ChevronRight, Handshake, ListTodo, Loader2,
  Mail, MessageSquare, Phone, Send, Sparkles, Target,
  Wand2, X, Building2,
} from 'lucide-react'
import {
  api, CampaignLeadReply, Lead, LeadComment, LeadOutreachSummary, PipelineLead,
  SalesActivity, SalesAppointment, SalesTask, SalesUserProfile, TeamMember,
} from '../lib/api'
import LeadMetaKeynote from './LeadMetaKeynote'
import CampaignReplyThread from './campaign/CampaignReplyThread'
import SalesPipelineStageRail from './SalesPipelineStageRail'
import SalesResolveModal from './SalesResolveModal'
import { SalesResolveTarget } from '../lib/salesResolve'

const CALL_OUTCOMES = [
  { id: 'reached', label: 'Erreicht' },
  { id: 'voicemail', label: 'Mailbox' },
  { id: 'no_answer', label: 'Kein Ergebnis' },
  { id: 'wrong_number', label: 'Falsche Nummer' },
  { id: 'callback', label: 'Rückruf vereinbart' },
  { id: 'callback_done', label: 'Rückruf durchgeführt' },
] as const

type QuickPanel = 'call' | 'task' | 'appt' | null

type Props = {
  lead: PipelineLead
  onClose: () => void
  onRefresh: () => void
  onOpenFullProfile?: (lead: Lead) => void
  onStageChange?: (status: string) => Promise<void>
}

function avatarColor(name: string) {
  let h = 0
  for (let i = 0; i < name.length; i++) h = name.charCodeAt(i) + ((h << 5) - h)
  const hues = ['#6366f1', '#0ea5e9', '#10b981', '#f59e0b', '#ec4899']
  return hues[Math.abs(h) % hues.length]
}

function UserAvatar({ name, url, size = 'md' }: { name: string; url?: string | null; size?: 'sm' | 'md' }) {
  const dim = size === 'sm' ? 'w-8 h-8 text-xs' : 'w-10 h-10 text-sm'
  if (url) {
    return <img src={url} alt="" className={`${dim} rounded-full object-cover ring-2 ring-white/10`} />
  }
  const initials = name.split(/\s+/).map(w => w[0]).join('').slice(0, 2).toUpperCase() || '?'
  return (
    <div
      className={`${dim} rounded-full flex items-center justify-center font-bold text-white shrink-0 ring-2 ring-white/10`}
      style={{ background: avatarColor(name) }}
    >
      {initials}
    </div>
  )
}

function renderCommentBody(body: string, team: TeamMember[]) {
  const parts = body.split(/(@[\wÄÖÜäöüß.-]+)/g)
  return parts.map((part, i) => {
    const m = part.match(/^@(.+)$/)
    if (m) {
      const hit = team.find(t => t.display_name.toLowerCase().includes(m[1].toLowerCase()))
      return (
        <span key={i} className="text-brand-300 font-medium">
          @{hit?.display_name || m[1]}
        </span>
      )
    }
    return <span key={i}>{part}</span>
  })
}

export default function SalesLeadDetailPanel({
  lead,
  onClose,
  onRefresh,
  onOpenFullProfile,
  onStageChange,
}: Props) {
  const [fullLead, setFullLead] = useState<Lead | null>(null)
  const [activities, setActivities] = useState<SalesActivity[]>([])
  const [comments, setComments] = useState<LeadComment[]>([])
  const [outreach, setOutreach] = useState<LeadOutreachSummary | null>(null)
  const [campaignReplies, setCampaignReplies] = useState<CampaignLeadReply[]>([])
  const [tasks, setTasks] = useState<SalesTask[]>([])
  const [appts, setAppts] = useState<SalesAppointment[]>([])
  const [team, setTeam] = useState<TeamMember[]>([])
  const [me, setMe] = useState<SalesUserProfile | null>(null)
  const [loading, setLoading] = useState(true)
  const [commentDraft, setCommentDraft] = useState('')
  const [commentBusy, setCommentBusy] = useState(false)
  const [aiBusy, setAiBusy] = useState(false)
  const [mentionQuery, setMentionQuery] = useState<string | null>(null)
  const [mentionIds, setMentionIds] = useState<string[]>([])
  const [quick, setQuick] = useState<QuickPanel>(null)
  const [callOutcome, setCallOutcome] = useState('reached')
  const [callNotes, setCallNotes] = useState('')
  const [callFollowUp, setCallFollowUp] = useState('')
  const [taskTitle, setTaskTitle] = useState('')
  const [taskDue, setTaskDue] = useState('')
  const [apptTitle, setApptTitle] = useState('')
  const [apptStart, setApptStart] = useState('')
  const [apptLocation, setApptLocation] = useState('')
  const [resolveTarget, setResolveTarget] = useState<SalesResolveTarget | null>(null)
  const [activitiesExpanded, setActivitiesExpanded] = useState(false)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  const loadLeadContext = useCallback(async () => {
    setLoading(true)
    try {
      const [leadRes, timelineRes, commentsRes, outreachRes, repliesRes, tasksRes, apptsRes, teamRes, meRes] = await Promise.all([
        api.getLead(lead.id),
        api.getLeadTimeline(lead.id),
        api.getLeadComments(lead.id),
        api.getLeadOutreach(lead.id),
        api.getLeadCampaignReplies(lead.id),
        api.getSalesTasks({ lead_id: lead.id }),
        api.getAppointments({ lead_id: lead.id }),
        api.getSalesTeam(),
        api.getSalesMe(),
      ])
      setFullLead(leadRes)
      setActivities(timelineRes)
      setComments(commentsRes)
      setOutreach(outreachRes)
      setCampaignReplies(repliesRes)
      setTasks(tasksRes)
      setAppts(apptsRes)
      setTeam(teamRes)
      setMe(meRes)
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }, [lead.id])

  useEffect(() => { loadLeadContext() }, [loadLeadContext])

  const activityItems = useMemo(() => {
    const items: {
      id: string
      kind: 'call' | 'task' | 'appt'
      entityId: number
      title: string
      sub?: string
      at: string
      meta?: string
      done: boolean
      canDismiss: boolean
    }[] = []

    const taskIdsOnOpenCalls = new Set<number>()
    for (const act of activities) {
      if (act.activity_type !== 'call' || act.payload?.dismissed) continue
      const tid = Number(act.payload?.task_id)
      if (tid) taskIdsOnOpenCalls.add(tid)
    }

    for (const t of tasks) {
      if (taskIdsOnOpenCalls.has(t.id)) continue
      const taskAct = activities.find(
        a => a.activity_type === 'task_created' && Number(a.payload?.task_id) === t.id,
      )
      if (taskAct?.payload?.dismissed) continue
      const resolved = !!(taskAct?.payload?.resolved) || t.status === 'done'
      items.push({
        id: `task-${t.id}`,
        kind: 'task',
        entityId: t.id,
        title: t.title,
        sub: resolved
          ? String(taskAct?.payload?.resolution_label ?? 'Erledigt')
          : PRIORITY_LABEL(t.priority),
        at: t.due_at || t.created_at,
        meta: t.due_at ? new Date(t.due_at).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' }) : undefined,
        done: resolved,
        canDismiss: !!(taskAct?.payload?.resolved),
      })
    }
    for (const a of appts) {
      const apptAct = activities.find(
        act => act.activity_type === 'appointment' && Number(act.payload?.appointment_id) === a.id,
      )
      if (apptAct?.payload?.dismissed) continue
      const resolved = !!(apptAct?.payload?.resolved) || a.status === 'completed'
      items.push({
        id: `appt-${a.id}`,
        kind: 'appt',
        entityId: a.id,
        title: a.title,
        sub: resolved
          ? String(apptAct?.payload?.resolution_label ?? 'Erledigt')
          : (a.location || 'Termin'),
        at: a.starts_at,
        meta: new Date(a.starts_at).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' }),
        done: resolved,
        canDismiss: !!(apptAct?.payload?.resolved),
      })
    }
    for (const act of activities) {
      if (act.activity_type !== 'call' || act.payload?.dismissed) continue
      const resolved = !!act.payload?.resolved
      items.push({
        id: `call-${act.id}`,
        kind: 'call',
        entityId: act.id,
        title: act.title,
        sub: act.body
          || String(act.payload?.resolution_label ?? '')
          || OUTCOME_LABEL(String(act.payload?.outcome ?? '')),
        at: act.occurred_at,
        meta: new Date(act.occurred_at).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' }),
        done: resolved,
        canDismiss: resolved,
      })
    }
    return items.sort((a, b) => new Date(b.at).getTime() - new Date(a.at).getTime())
  }, [tasks, appts, activities])

  const openActivityCount = useMemo(
    () => activityItems.filter(i => !i.done).length,
    [activityItems],
  )

  const openActivityResolve = (item: (typeof activityItems)[0]) => {
    if (item.done) return
    setResolveTarget({
      title: item.title,
      body: item.sub,
      leadId: lead.id,
      leadName: lead.company_name,
      kind: item.kind === 'appt' ? 'appointment' : item.kind,
      entityId: item.entityId,
      done: false,
    })
  }

  const dismissActivity = async (item: (typeof activityItems)[0]) => {
    const itemType = item.kind === 'appt' ? 'appointment' : item.kind
    try {
      await api.dismissSalesItem({
        lead_id: lead.id,
        item_type: itemType,
        item_id: item.entityId,
      })
      await loadLeadContext()
      onRefresh()
    } catch (e) {
      console.error(e)
    }
  }

  const handleActivityCheck = (item: (typeof activityItems)[0], e: React.MouseEvent) => {
    e.stopPropagation()
    if (item.done && item.canDismiss) {
      void dismissActivity(item)
      return
    }
    if (!item.done) openActivityResolve(item)
  }

  const insertMention = (member: TeamMember) => {
    const tag = `@${member.display_name} `
    setCommentDraft(d => (d.endsWith('@') || d.endsWith('@' + (mentionQuery || '')) ? d.replace(/@[\wÄÖÜäöüß.-]*$/, tag) : d + tag))
    setMentionIds(prev => (prev.includes(member.user_id) ? prev : [...prev, member.user_id]))
    setMentionQuery(null)
    textareaRef.current?.focus()
  }

  const onCommentInput = (value: string) => {
    setCommentDraft(value)
    const m = value.match(/@([\wÄÖÜäöüß.-]*)$/)
    setMentionQuery(m ? m[1] : null)
  }

  const polishComment = async () => {
    if (!commentDraft.trim()) return
    setAiBusy(true)
    try {
      const res = await api.polishCommentText(commentDraft, lead.company_name)
      setCommentDraft(res.text)
    } finally {
      setAiBusy(false)
    }
  }

  const submitComment = async () => {
    if (!commentDraft.trim() || !me) return
    setCommentBusy(true)
    try {
      await api.createLeadComment(lead.id, {
        body: commentDraft.trim(),
        mention_user_ids: mentionIds,
        author_name: me.display_name,
        author_avatar_url: me.avatar_url,
      })
      setCommentDraft('')
      setMentionIds([])
      await loadLeadContext()
      onRefresh()
    } finally {
      setCommentBusy(false)
    }
  }

  const saveCall = async () => {
    setCommentBusy(true)
    try {
      await api.logCall({
        lead_id: lead.id,
        outcome: callOutcome,
        notes: callNotes || undefined,
        follow_up_at: callOutcome === 'callback' && callFollowUp
          ? new Date(callFollowUp).toISOString()
          : undefined,
      })
      setQuick(null)
      setCallOutcome('reached')
      setCallNotes('')
      setCallFollowUp('')
      await loadLeadContext()
      onRefresh()
    } finally {
      setCommentBusy(false)
    }
  }

  const saveTask = async () => {
    if (!taskTitle.trim()) return
    await api.createSalesTask({
      lead_id: lead.id,
      title: taskTitle.trim(),
      due_at: taskDue || undefined,
      priority: 'medium',
    })
    setQuick(null)
    setTaskTitle('')
    setTaskDue('')
    await loadLeadContext()
    onRefresh()
  }

  const saveAppt = async () => {
    if (!apptTitle.trim() || !apptStart) return
    await api.createAppointment({
      lead_id: lead.id,
      title: apptTitle.trim(),
      starts_at: new Date(apptStart).toISOString(),
      location: apptLocation || undefined,
    })
    setQuick(null)
    setApptTitle('')
    setApptStart('')
    setApptLocation('')
    await loadLeadContext()
    onRefresh()
  }

  const filteredMentions = mentionQuery !== null
    ? team.filter(t => t.display_name.toLowerCase().includes(mentionQuery.toLowerCase()))
    : []

  const display = fullLead || lead

  return (
    <div className="sales-slideover sales-slideover-wide fancy-fade-in" onClick={e => e.stopPropagation()}>
      <div className="flex items-start justify-between mb-6 gap-4">
        <div className="min-w-0 flex-1">
          <div className="keynote-kicker mb-1"><Handshake className="w-3.5 h-3.5" /> Sales · Lead</div>
          <h3 className="text-2xl font-bold truncate">{display.company_name}</h3>
          <div className="flex flex-wrap items-center gap-2 mt-2">
            <span className="flex items-center gap-1 text-xs font-semibold text-emerald-400">
              <Target className="w-3.5 h-3.5" />
              {(display.lead_score ?? lead.lead_score).toFixed(0)}
            </span>
            <span className="badge bg-brand-500/20 text-brand-300 capitalize">
              {display.status === 'waiting' ? 'Gewartet' : display.status}
            </span>
          </div>
        </div>
        <button type="button" onClick={onClose} className="p-2 rounded-xl hover:bg-slate-800/80 text-slate-500 shrink-0">
          <X className="w-5 h-5" />
        </button>
      </div>

      <LeadMetaKeynote
        lead={display}
        leadId={lead.id}
        editable
        extended
        className="mb-6"
        onLeadUpdated={updated => {
          setFullLead(updated)
          onRefresh()
        }}
      />

      {loading ? (
        <div className="flex items-center justify-center py-20 text-slate-500">
          <Loader2 className="w-8 h-8 animate-spin text-brand-400" />
        </div>
      ) : (
        <>
          {onStageChange && (
            <div className="mb-6">
              <SalesPipelineStageRail lead={lead} onStageChange={onStageChange} />
            </div>
          )}

          <CampaignReplyThread
            replies={campaignReplies}
            leadId={lead.id}
            className="mb-6"
          />

          {/* E-Mail Marketing */}
          <section className="sales-cinema-section mb-6">
            <h4 className="sales-section-title">
              <Mail className="w-4 h-4" /> E-Mail-Marketing
            </h4>
            {!outreach?.campaigns.length ? (
              <p className="text-xs text-slate-600 px-1">Noch keine Kampagne für diesen Lead.</p>
            ) : (
              <div className="space-y-3">
                {outreach.campaigns.map(c => (
                  <div key={c.enrollment_id} className="sales-outreach-card">
                    <div className="flex items-center justify-between gap-2 mb-2">
                      <p className="font-semibold text-sm text-white truncate">{c.campaign_name}</p>
                      <span className="text-[10px] uppercase tracking-wider text-slate-500">{c.enrollment_status}</span>
                    </div>
                    <div className="flex items-center gap-3 mb-3">
                      <div className="sales-open-score" title="Opening Rate Score">
                        <span className="text-[10px] text-slate-500 uppercase">Open Score</span>
                        <span className="text-lg font-bold tabular-nums text-brand-300">{c.open_score.toFixed(0)}</span>
                      </div>
                      <p className="text-[10px] text-slate-600">Aktuelle Runde: {c.current_step_order}</p>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {c.rounds.map(r => (
                        <div
                          key={r.step_order}
                          className={`sales-round-chip ${r.status === 'sent' ? 'sales-round-sent' : r.status === 'pending' ? 'sales-round-pending' : ''}`}
                          title={r.subject || undefined}
                        >
                          <span className="font-medium">{r.label}</span>
                          <span className="text-[10px] opacity-80 capitalize">{r.status === 'sent' ? 'Gesendet' : r.status === 'pending' ? 'Geplant' : r.status}</span>
                          {r.sent_at && (
                            <span className="text-[9px] text-slate-500 block">
                              {new Date(r.sent_at).toLocaleDateString('de-DE')}
                            </span>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Aktivitäten Kino */}
          <section className="sales-cinema-section mb-6">
            <button
              type="button"
              className="sales-activities-clipper w-full"
              onClick={() => setActivitiesExpanded(v => !v)}
              aria-expanded={activitiesExpanded}
            >
              <div className="flex items-center gap-2 min-w-0 flex-1">
                <Sparkles className="w-4 h-4 text-brand-400 shrink-0" />
                <span className="text-[10px] uppercase tracking-widest font-semibold text-brand-400/90">
                  Historie
                </span>
                <span className="text-[10px] text-slate-500 tabular-nums">
                  {activityItems.length} Einträge
                  {openActivityCount > 0 && (
                    <span className="text-amber-400/90"> · {openActivityCount} offen</span>
                  )}
                </span>
              </div>
              <ChevronDown
                className={`w-5 h-5 text-slate-500 shrink-0 transition-transform duration-200 ${
                  activitiesExpanded ? 'rotate-180' : ''
                }`}
              />
            </button>

            {activitiesExpanded && (
              <div className="sales-activities-body mt-4">
            <div className="grid grid-cols-3 gap-2 mb-4">
              <button type="button" onClick={() => setQuick(quick === 'call' ? null : 'call')} className={`sales-action-tile ${quick === 'call' ? 'sales-action-tile-active' : ''}`}>
                <Phone className="w-5 h-5" />
                <span>Anruf</span>
              </button>
              <button type="button" onClick={() => { setQuick(quick === 'task' ? null : 'task'); setTaskTitle(`Follow-up: ${lead.company_name}`) }} className={`sales-action-tile ${quick === 'task' ? 'sales-action-tile-active' : ''}`}>
                <ListTodo className="w-5 h-5" />
                <span>Aufgabe</span>
              </button>
              <button type="button" onClick={() => { setQuick(quick === 'appt' ? null : 'appt'); setApptTitle(`Meeting: ${lead.company_name}`) }} className={`sales-action-tile ${quick === 'appt' ? 'sales-action-tile-active' : ''}`}>
                <Calendar className="w-5 h-5" />
                <span>Termin</span>
              </button>
            </div>

            {quick === 'call' && (
              <div className="sales-quick-form mb-4">
                <select className="input text-sm" value={callOutcome} onChange={e => setCallOutcome(e.target.value)}>
                  {CALL_OUTCOMES.map(o => <option key={o.id} value={o.id}>{o.label}</option>)}
                </select>
                <textarea className="input text-sm mt-2 min-h-[72px]" placeholder="Gesprächsnotiz…" value={callNotes} onChange={e => setCallNotes(e.target.value)} />
                {callOutcome === 'callback' && (
                  <input
                    type="datetime-local"
                    className="input text-sm mt-2"
                    value={callFollowUp}
                    onChange={e => setCallFollowUp(e.target.value)}
                    required
                  />
                )}
                <button type="button" className="btn-primary w-full mt-3 text-sm" onClick={saveCall}>Protokoll speichern</button>
              </div>
            )}
            {quick === 'task' && (
              <div className="sales-quick-form mb-4">
                <input className="input text-sm" value={taskTitle} onChange={e => setTaskTitle(e.target.value)} placeholder="Aufgabe" />
                <input type="datetime-local" className="input text-sm mt-2" value={taskDue} onChange={e => setTaskDue(e.target.value)} />
                <button type="button" className="btn-primary w-full mt-3 text-sm" onClick={saveTask}>Aufgabe anlegen</button>
              </div>
            )}
            {quick === 'appt' && (
              <div className="sales-quick-form mb-4">
                <input className="input text-sm" value={apptTitle} onChange={e => setApptTitle(e.target.value)} />
                <input type="datetime-local" className="input text-sm mt-2" value={apptStart} onChange={e => setApptStart(e.target.value)} />
                <input className="input text-sm mt-2" placeholder="Ort" value={apptLocation} onChange={e => setApptLocation(e.target.value)} />
                <button type="button" className="btn-primary w-full mt-3 text-sm" onClick={saveAppt}>Termin planen</button>
              </div>
            )}

            <div className="space-y-2 max-h-[280px] overflow-y-auto pr-1">
              {activityItems.length === 0 ? (
                <p className="text-xs text-slate-600 text-center py-6">Noch keine Aktivitäten für diesen Lead.</p>
              ) : activityItems.map(item => (
                <div
                  key={item.id}
                  className={`sales-activity-row group flex items-stretch ${item.done ? 'sales-activity-done' : ''}`}
                >
                  <button
                    type="button"
                    className="flex flex-1 items-center gap-3 min-w-0 text-left disabled:cursor-default"
                    disabled={item.done}
                    onClick={() => openActivityResolve(item)}
                  >
                    {item.done ? (
                      <div className="sales-activity-icon-done">
                        <Check className="w-4 h-4" strokeWidth={2.5} />
                      </div>
                    ) : (
                      <div className={`sales-activity-icon sales-activity-${item.kind}`}>
                        {item.kind === 'task' ? <ListTodo className="w-4 h-4" />
                          : item.kind === 'call' ? <Phone className="w-4 h-4" />
                            : <Calendar className="w-4 h-4" />}
                      </div>
                    )}
                    <div className="flex-1 min-w-0">
                      <p className={`text-sm font-medium truncate ${item.done ? 'line-through text-slate-500 decoration-slate-600' : 'text-slate-100'}`}>
                        {item.title}
                      </p>
                      <p className={`text-[10px] ${item.done ? 'line-through text-slate-600' : 'text-slate-500'}`}>
                        {item.sub}{item.meta ? ` · ${item.meta}` : ''}
                      </p>
                      {item.done && item.canDismiss && (
                        <p className="text-[10px] text-emerald-400/90 mt-0.5 font-medium">
                          Erneut klicken zum Ausblenden
                        </p>
                      )}
                    </div>
                    {!item.done && (
                      <ChevronRight className="w-4 h-4 text-slate-600 shrink-0 opacity-60 group-hover:opacity-100" />
                    )}
                  </button>
                  <div
                    className={`shrink-0 flex items-center justify-center border-l border-slate-800/50 ${
                      item.done && item.canDismiss ? 'sales-activity-dismiss-col' : 'w-10'
                    } ${item.done ? 'bg-emerald-500/10' : ''}`}
                  >
                    {item.done ? (
                      item.canDismiss ? (
                        <button
                          type="button"
                          aria-label="Erledigten Eintrag ausblenden"
                          title="Erneut klicken zum Ausblenden"
                          onClick={e => handleActivityCheck(item, e)}
                          className="sales-activity-dismiss-btn"
                        >
                          <Check className="w-4 h-4 shrink-0" strokeWidth={2.5} />
                          <span className="sales-activity-dismiss-label">Ausblenden</span>
                        </button>
                      ) : (
                        <Check className="w-4 h-4 text-emerald-400 mx-auto" strokeWidth={2.5} aria-hidden />
                      )
                    ) : (
                      <button
                        type="button"
                        aria-label="Erledigen"
                        onClick={e => handleActivityCheck(item, e)}
                        className="w-full h-full flex items-center justify-center text-slate-500 hover:text-brand-300 hover:bg-brand-500/10"
                      >
                        <Check className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
              </div>
            )}
          </section>

          {/* Kommentare */}
          <section className="sales-comments-keynote mb-6">
            <h4 className="sales-section-title mb-4">
              <MessageSquare className="w-4 h-4" /> Kommentare
            </h4>
            <div className="space-y-4 max-h-[280px] overflow-y-auto pr-1 mb-4">
              {comments.length === 0 ? (
                <p className="text-xs text-slate-600 text-center py-4">Noch keine Kommentare — starte die Unterhaltung.</p>
              ) : comments.map(c => (
                <div key={c.id} className="flex gap-3 sales-comment-bubble">
                  <UserAvatar name={c.author_name} url={c.author_avatar_url} />
                  <div className="flex-1 min-w-0">
                    <div className="flex items-baseline gap-2 flex-wrap">
                      <span className="text-sm font-semibold text-white">{c.author_name}</span>
                      <span className="text-[10px] text-slate-600">
                        {new Date(c.created_at).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' })}
                      </span>
                    </div>
                    <p className="text-sm text-slate-300 mt-1 leading-relaxed whitespace-pre-wrap">
                      {renderCommentBody(c.body, team)}
                    </p>
                  </div>
                </div>
              ))}
            </div>

            <div className="sales-comment-compose">
              <div className="flex gap-3">
                {me && <UserAvatar name={me.display_name} url={me.avatar_url} size="sm" />}
                <div className="flex-1 relative">
                  <textarea
                    ref={textareaRef}
                    className="sales-comment-input"
                    rows={3}
                    placeholder="Kommentar… @Name zum Taggen"
                    value={commentDraft}
                    onChange={e => onCommentInput(e.target.value)}
                  />
                  {filteredMentions.length > 0 && mentionQuery !== null && (
                    <div className="sales-mention-popover">
                      {filteredMentions.map(m => (
                        <button key={m.user_id} type="button" onClick={() => insertMention(m)} className="sales-mention-item">
                          <UserAvatar name={m.display_name} size="sm" />
                          <span>{m.display_name}</span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
              <div className="flex items-center justify-between mt-3 gap-2">
                <button type="button" onClick={polishComment} disabled={aiBusy || !commentDraft.trim()} className="btn-secondary text-xs flex items-center gap-1.5">
                  <Wand2 className={`w-3.5 h-3.5 ${aiBusy ? 'animate-pulse' : ''}`} />
                  KI formulieren
                </button>
                <button type="button" onClick={submitComment} disabled={commentBusy || !commentDraft.trim()} className="btn-primary text-xs flex items-center gap-1.5">
                  <Send className="w-3.5 h-3.5" />
                  {commentBusy ? '…' : 'Senden'}
                </button>
              </div>
            </div>
          </section>

          {resolveTarget && !resolveTarget.done && (
            <SalesResolveModal
              target={resolveTarget}
              onClose={() => setResolveTarget(null)}
              onResolved={async () => {
                setActivitiesExpanded(true)
                await loadLeadContext()
                onRefresh()
              }}
            />
          )}

          {fullLead && onOpenFullProfile && (
            <button
              type="button"
              onClick={() => onOpenFullProfile(fullLead)}
              className="btn-secondary w-full text-sm flex items-center justify-center gap-2"
            >
              <Building2 className="w-4 h-4" />
              Vollständiges Lead-Profil
            </button>
          )}
        </>
      )}
    </div>
  )
}

function PRIORITY_LABEL(p: string) {
  return p === 'high' ? 'Hoch' : p === 'low' ? 'Niedrig' : 'Mittel'
}

function OUTCOME_LABEL(outcome: string) {
  const map: Record<string, string> = {
    reached: 'Erreicht',
    voicemail: 'Mailbox',
    no_answer: 'Kein Ergebnis',
    wrong_number: 'Falsche Nummer',
    callback: 'Rückruf vereinbart',
    callback_done: 'Rückruf durchgeführt',
  }
  return map[outcome] || outcome || 'Anruf'
}
