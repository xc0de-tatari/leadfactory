import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Mail, Plus, Play, Pause, Users, Clock, Variable, ChevronRight,
  Send, Pencil, BarChart3, X, Layers, Hourglass, Calendar, Sparkles,
} from 'lucide-react'
import CampaignMarketingCalendar from './campaign/CampaignMarketingCalendar'
import CampaignPlanAgent from './campaign/CampaignPlanAgent'
import ScheduleDateTimePicker, { initialScheduleLocal } from './ScheduleDateTimePicker'
import CampaignPerformance from './CampaignPerformance'
import {
  api, EmailCampaign, EmailCampaignStep, EmailPreviewResult, EmailSender, Lead,
} from '../lib/api'
import {
  DEFAULT_STEP_BODY,
} from '../lib/emailTemplates'
import InboundReplySetup from './campaign/InboundReplySetup'
import OutreachSendingSetup from './OutreachSendingSetup'
import OutreachAccountSwitcher from './campaign/OutreachAccountSwitcher'
import CampaignAudiencePicker from './CampaignAudiencePicker'
import { useOutreachActiveSender } from '../hooks/useOutreachActiveSender'
import { parseOutreachSelectValue } from '../lib/outreachActiveSender'
import CampaignSequenceWorkspace from './CampaignSequenceWorkspace'
import AppAbstractBackdrop from './AppAbstractBackdrop'
import KeynoteHint, { statusHintVariant } from './KeynoteHint'

type HubView = 'list' | 'calendar' | 'editor' | 'senders' | 'performance'
type ListTab = 'campaigns' | 'calendar'

function emptyStep(order: number): EmailCampaignStep {
  return {
    step_order: order,
    delay_days: order === 1 ? 0 : 3,
    subject: '',
    body_html: DEFAULT_STEP_BODY,
  }
}

export default function CampaignsHub() {
  const [view, setView] = useState<HubView>('list')
  const [listTab, setListTab] = useState<ListTab>('campaigns')
  const [campaigns, setCampaigns] = useState<EmailCampaign[]>([])
  const [senders, setSenders] = useState<EmailSender[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState('')
  const [planAgentOpen, setPlanAgentOpen] = useState(false)
  const [sendersPanel, setSendersPanel] = useState<'account' | 'domains'>('account')
  const { activeSender, selectSender } = useOutreachActiveSender(senders)

  const [editing, setEditing] = useState<EmailCampaign | null>(null)
  const [performanceId, setPerformanceId] = useState<number | null>(null)
  const [steps, setSteps] = useState<EmailCampaignStep[]>([emptyStep(1)])
  const [activeStep, setActiveStep] = useState(0)
  const [maxPerDay, setMaxPerDay] = useState(500)
  const [windowStart, setWindowStart] = useState('09:00')
  const [windowEnd, setWindowEnd] = useState('17:00')
  const [selectedSenderIds, setSelectedSenderIds] = useState<number[]>([])

  const [previewLead, setPreviewLead] = useState<Lead | null>(null)
  const [preview, setPreview] = useState<EmailPreviewResult | null>(null)
  const [previewError, setPreviewError] = useState<string | null>(null)
  const [audienceLeads, setAudienceLeads] = useState<Lead[]>([])
  const [leadSearch, setLeadSearch] = useState('')
  const [selectedLeadIds, setSelectedLeadIds] = useState<number[]>([])
  const [launchMode, setLaunchMode] = useState<'now' | 'schedule'>('now')
  const [scheduledAt, setScheduledAt] = useState(() => initialScheduleLocal(24))

  const buildLeadFilter = useCallback(
    () => ({
      has_email: true,
      audience_mode: 'selected' as const,
      lead_ids: selectedLeadIds,
    }),
    [selectedLeadIds],
  )

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [c, s] = await Promise.all([api.getEmailCampaigns(), api.getEmailSenders()])
      setCampaigns(c)
      setSenders(s)
    } catch {
      setCampaigns([])
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  const handleOutreachAccountSelect = (value: string) => {
    const parsed = parseOutreachSelectValue(value)
    if (parsed.panel === 'domains') {
      setSendersPanel('domains')
      setView('senders')
      return
    }
    selectSender(parsed.senderId)
    setSendersPanel('account')
  }

  const openAccountSettings = () => {
    setSendersPanel('account')
    setView('senders')
  }

  const openNew = () => {
    setEditing({
      id: 0,
      name: 'Neue Kampagne',
      status: 'draft',
      lead_filter: { has_email: true, audience_mode: 'selected', lead_ids: [] },
      timezone: 'Europe/Berlin',
      max_per_day: 500,
      sender_ids: [],
      created_at: '',
      updated_at: '',
      steps: [],
    })
    setSteps([emptyStep(1)])
    setActiveStep(0)
    setMaxPerDay(500)
    setSelectedSenderIds(activeSender ? [activeSender.id] : [])
    setSelectedLeadIds([])
    setPreview(null)
    setView('editor')
  }

  const openPerformance = (c: EmailCampaign) => {
    setPerformanceId(c.id)
    setView('performance')
  }

  const openEdit = async (c: EmailCampaign) => {
    setEditing(c)
    setSteps(c.steps.length ? c.steps : [emptyStep(1)])
    setActiveStep(0)
    setMaxPerDay(c.max_per_day)
    const ids = c.sender_ids || []
    setSelectedSenderIds(
      ids.length ? ids : activeSender ? [activeSender.id] : [],
    )
    const lf = c.lead_filter || {}
    setSelectedLeadIds(Array.isArray(lf.lead_ids) ? (lf.lead_ids as number[]) : [])
    if (c.send_window_start) setWindowStart(String(c.send_window_start).slice(0, 5))
    if (c.send_window_end) setWindowEnd(String(c.send_window_end).slice(0, 5))
    if (c.status === 'scheduled' && c.scheduled_start_at) {
      setLaunchMode('schedule')
      const d = new Date(c.scheduled_start_at)
      const pad = (n: number) => String(n).padStart(2, '0')
      setScheduledAt(
        `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`,
      )
    } else {
      setLaunchMode('now')
      setScheduledAt(initialScheduleLocal(24))
    }
    setView('editor')
  }

  const currentStep = steps[activeStep] ?? steps[0]

  const updateStep = (patch: Partial<EmailCampaignStep>) => {
    setSteps(prev => prev.map((s, i) => (i === activeStep ? { ...s, ...patch } : s)))
  }

  const addStep = () => {
    const order = steps.length + 1
    setSteps(prev => [...prev, emptyStep(order)])
    setActiveStep(steps.length)
  }

  const removeStep = (index: number) => {
    if (steps.length <= 1) return
    setSteps(prev =>
      prev
        .filter((_, i) => i !== index)
        .map((s, i) => ({ ...s, step_order: i + 1 })),
    )
    setActiveStep(prev => {
      if (index < prev) return prev - 1
      if (index === prev) return Math.max(0, prev - 1)
      return prev
    })
  }

  /** Empfänger aus „Empfänger“-Block → automatisch Vorschau-Lead (nicht nur Suche). */
  useEffect(() => {
    if (!selectedLeadIds.length) {
      setAudienceLeads([])
      return
    }
    let cancelled = false
    api
      .getLeads({
        lead_ids: selectedLeadIds,
        page: 1,
        page_size: Math.max(selectedLeadIds.length, 1),
      })
      .then(res => {
        if (cancelled) return
        setAudienceLeads(res.items)
        setPreviewLead(prev => {
          if (prev && selectedLeadIds.includes(prev.id)) return prev
          return res.items[0] ?? null
        })
      })
      .catch(() => {
        if (!cancelled) setAudienceLeads([])
      })
    return () => {
      cancelled = true
    }
  }, [selectedLeadIds])

  const runPreview = useCallback(async () => {
    const subject = (currentStep?.subject || '').trim()
    if (!previewLead || !subject) {
      setPreview(null)
      setPreviewError(null)
      return
    }
    try {
      const previewSenderId =
        selectedSenderIds[0] ?? (activeSender ? activeSender.id : undefined)
      const p = await api.previewEmail({
        lead_id: previewLead.id,
        subject,
        body_html: currentStep.body_html || DEFAULT_STEP_BODY,
        ...(previewSenderId ? { sender_id: previewSenderId } : {}),
      })
      setPreview(p)
      setPreviewError(null)
    } catch (e) {
      setPreview(null)
      setPreviewError(e instanceof Error ? e.message : 'Vorschau fehlgeschlagen')
    }
  }, [previewLead, currentStep, selectedSenderIds, activeSender])

  useEffect(() => {
    const t = setTimeout(runPreview, 400)
    return () => clearTimeout(t)
  }, [runPreview])

  const searchPreviewLead = async (q: string) => {
    setLeadSearch(q)
    if (q.length < 2) return
    const res = await api.getLeads({ search: q, page_size: 5, has_email: true })
    if (res.items[0]) setPreviewLead(res.items[0])
  }

  const persistCampaign = async (): Promise<number | null> => {
    if (!editing) return null
    const payload = {
      name: editing.name,
      max_per_day: maxPerDay,
      sender_ids: selectedSenderIds,
      send_window_start: windowStart,
      send_window_end: windowEnd,
      lead_filter: buildLeadFilter(),
    }
    let id = editing.id
    if (id === 0) {
      const created = await api.createEmailCampaign({ steps, ...payload })
      id = created.id
    } else {
      await api.updateEmailCampaign(id, payload)
      await api.replaceCampaignSteps(id, steps)
    }
    const fresh = await api.getEmailCampaign(id)
    setEditing(fresh)
    setSteps(fresh.steps.length ? fresh.steps : steps)
    return id
  }

  const saveCampaign = async () => {
    setSaving(true)
    setMessage('')
    try {
      const id = await persistCampaign()
      if (!id) return
      setMessage('Kampagne gespeichert')
      await load()
    } catch (e: unknown) {
      setMessage(`Fehler: ${e instanceof Error ? e.message : 'Speichern fehlgeschlagen'}`)
    } finally {
      setSaving(false)
    }
  }

  const showStatus = (text: string) => {
    setMessage(text)
    requestAnimationFrame(() => {
      document.getElementById('campaign-status')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
    })
  }

  const planCampaign = async () => {
    if (!editing) return
    if (!selectedSenderIds.length) {
      showStatus('Fehler: Mindestens einen Absender-Account ankreuzen.')
      return
    }
    if (!scheduledAt) {
      showStatus('Fehler: Datum und Uhrzeit im Kalender wählen.')
      return
    }
    const missingSubjects = steps.filter(s => !(s.subject || '').trim()).map(s => s.step_order)
    if (missingSubjects.length) {
      showStatus(`Fehler: Betreff fehlt in Runde ${missingSubjects.join(', ')}.`)
      return
    }
    setSaving(true)
    showStatus('Speichert und plant Kampagne…')
    try {
      const id = await persistCampaign()
      if (!id) return
      const iso = new Date(scheduledAt).toISOString()
      const res = await api.scheduleEmailCampaign(id, {
        scheduled_start_at: iso,
        auto_activate: true,
        sender_ids: selectedSenderIds,
        enroll_now: true,
      })
      showStatus(res.message || `Geplant ab ${scheduledAt}`)
      await load()
      const fresh = await api.getEmailCampaign(id)
      setEditing(fresh)
    } catch (e: unknown) {
      showStatus(`Fehler: ${e instanceof Error ? e.message : 'Planen'}`)
    } finally {
      setSaving(false)
    }
  }

  const activate = async () => {
    if (!editing) return
    if (!selectedSenderIds.length) {
      showStatus('Fehler: Mindestens einen Absender-Account unten ankreuzen (Checkbox).')
      return
    }
    if (selectedLeadIds.length === 0) {
      showStatus('Fehler: Mindestens einen Empfänger unter „Empfänger“ hinzufügen — oder „Test-Mail senden“.')
      return
    }
    const missingSubjects = steps
      .filter(s => !(s.subject || '').trim())
      .map(s => s.step_order)
    if (missingSubjects.length) {
      showStatus(`Fehler: Betreff fehlt in Runde ${missingSubjects.join(', ')}.`)
      return
    }
    setSaving(true)
    showStatus('Speichert und startet Kampagne… (kann einige Sekunden dauern)')
    try {
      const id = await persistCampaign()
      if (!id) return
      const res = await api.activateCampaign(id)
      const enroll = res.enroll as { enrolled?: number; matched?: number; skipped?: number } | undefined
      const enrolled = enroll?.enrolled ?? 0
      const matched = enroll?.matched ?? 0
      const scheduled = res.scheduled_outbox ?? 0
      let msg = `Kampagne aktiv · Modus: ${res.dispatch_mode}`
      if (enrolled === 0) {
        msg += ` · 0 Leads eingeschrieben (${matched} passen den Filter). Leads brauchen eine E-Mail-Adresse.`
      } else {
        msg += ` · ${enrolled} Leads · ${scheduled} Mail(s) in Warteschlange`
        if (scheduled === 0) {
          msg += ` (Versand nur ${windowStart}–${windowEnd} Uhr — außerhalb der Zeit wird gewartet)`
        }
      }
      showStatus(msg)
      await load()
      const fresh = await api.getEmailCampaign(id)
      setEditing(fresh)
    } catch (e: unknown) {
      const errText = e instanceof Error ? e.message : 'Aktivierung'
      showStatus(
        errText.includes('fetch') || errText.includes('Failed')
          ? 'Fehler: Backend nicht erreichbar — Terminal prüfen und uvicorn neu starten.'
          : `Fehler: ${errText}`,
      )
    } finally {
      setSaving(false)
    }
  }

  const stopCampaign = async (id: number) => {
    if (!id) {
      showStatus('Fehler: Kampagne zuerst speichern.')
      return
    }
    setSaving(true)
    try {
      const res = await api.pauseCampaign(id)
      showStatus(
        `Gestoppt — ${res.cancelled} geplante E-Mail(s) abgebrochen. Es werden keine weiteren Mails versendet.`,
      )
      const fresh = await api.getEmailCampaign(id)
      setEditing(fresh)
      await load()
    } catch (e: unknown) {
      showStatus(`Fehler: ${e instanceof Error ? e.message : 'Stoppen fehlgeschlagen'}`)
    } finally {
      setSaving(false)
    }
  }

  const sendTestMail = async () => {
    if (!editing || !previewLead) {
      showStatus('Fehler: Unten einen Lead für die Vorschau wählen (deine Test-E-Mail).')
      return
    }
    if (!selectedSenderIds.length) {
      showStatus('Fehler: Mindestens einen Absender-Account ankreuzen.')
      return
    }
    if (!(currentStep?.subject || '').trim()) {
      showStatus('Fehler: Betreff für die aktuelle Runde eintragen.')
      return
    }
    setSaving(true)
    try {
      const id = await persistCampaign()
      if (!id) return
      const res = await api.sendCampaignTestMail(id, {
        lead_id: previewLead.id,
        step_order: currentStep.step_order,
      })
      showStatus(
        `Test-Mail gesendet an ${res.to_email} · Betreff: „${res.subject}“ · Modus: ${res.dispatch_mode}`,
      )
    } catch (e: unknown) {
      showStatus(`Fehler: ${e instanceof Error ? e.message : 'Test-Mail'}`)
    } finally {
      setSaving(false)
    }
  }

  const statsLine = (c: EmailCampaign) => {
    const s = c.stats
    if (!s) return null
    const parts: string[] = []
    if (s.enrolled > 0) parts.push(`${s.enrolled} eingeschrieben`)
    if (s.sent > 0) parts.push(`${s.sent} gesendet`)
    if ((s.avg_open_score ?? 0) > 0) parts.push(`Ø Signal ${s.avg_open_score}`)
    return parts.length ? parts.join(' · ') : null
  }

  const statusLabel = (status: string) => {
    const map: Record<string, string> = {
      active: 'Aktiv',
      paused: 'Pausiert',
      draft: 'Entwurf',
      scheduled: 'Geplant',
      completed: 'Fertig',
    }
    return map[status] ?? status
  }

  const deleteCampaign = async (c: EmailCampaign) => {
    if (!window.confirm(`Kampagne „${c.name}" endgültig löschen?`)) return
    try {
      await api.deleteEmailCampaign(c.id)
      setMessage('Kampagne gelöscht')
      if (editing?.id === c.id) {
        setEditing(null)
        setView('list')
      }
      if (performanceId === c.id) {
        setPerformanceId(null)
        setView('list')
      }
      await load()
    } catch (e) {
      setMessage(e instanceof Error ? e.message : 'Löschen fehlgeschlagen')
    }
  }

  const salutationBadge = useMemo(() => {
    if (!preview?.salutation) return null
    const g = preview.salutation.geschlecht
    const color = g === 'male' ? 'text-brand-300' : g === 'female' ? 'text-pink-300' : 'text-slate-400'
    return (
      <span className={`text-xs ${color}`}>
        {preview.salutation.anrede}
        <span className="text-slate-600 ml-2">({preview.salutation.reason})</span>
      </span>
    )
  }, [preview])

  if (view === 'performance' && performanceId) {
    return (
      <AppAbstractBackdrop variant="whisper" className="fancy-fade-in hub-surface campaigns-hub">
        <CampaignPerformance
          campaignId={performanceId}
          onBack={() => {
            setPerformanceId(null)
            setView('list')
            load()
          }}
          onEdit={async () => {
            const c = await api.getEmailCampaign(performanceId)
            await openEdit(c)
          }}
        />
      </AppAbstractBackdrop>
    )
  }

  if (view === 'senders') {
    return (
      <AppAbstractBackdrop variant="whisper" className="fancy-fade-in hub-surface campaigns-hub outreach-settings-shell">
        <button
          type="button"
          className="text-sm text-slate-400 hover:text-slate-200 mb-6 block mx-auto"
          onClick={() => setView('list')}
        >
          ← Zurück
        </button>
        <InboundReplySetup onRefresh={load} />
        <OutreachSendingSetup
          senders={senders}
          onSendersChange={load}
          activeSender={activeSender}
          panelMode={sendersPanel}
          onPanelModeChange={setSendersPanel}
          onSelectSender={selectSender}
        />
      </AppAbstractBackdrop>
    )
  }

  if (view === 'editor' && editing) {
    return (
      <AppAbstractBackdrop variant="whisper" className="fancy-fade-in hub-surface campaigns-hub">
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <button type="button" className="text-sm text-slate-400 hover:text-slate-200" onClick={() => setView('list')}>
            ← Kampagnen
          </button>
          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn-secondary text-sm" disabled={saving} onClick={saveCampaign}>
              Speichern
            </button>
            <button
              type="button"
              className="btn-secondary text-sm flex items-center gap-2"
              disabled={saving}
              onClick={sendTestMail}
              title="Nur eine E-Mail an den Vorschau-Lead — keine Massenaktivierung"
            >
              <Mail className="w-4 h-4" />
              Test-Mail senden
            </button>
            {editing.status !== 'active' && editing.status !== 'scheduled' ? (
              launchMode === 'now' ? (
                <button type="button" className="btn-primary text-sm flex items-center gap-2" disabled={saving} onClick={activate}>
                  <Play className={`w-4 h-4 ${saving ? 'animate-pulse' : ''}`} />
                  {saving ? 'Startet…' : 'Jetzt starten'}
                </button>
              ) : (
                <button type="button" className="btn-primary text-sm flex items-center gap-2" disabled={saving} onClick={planCampaign}>
                  <Calendar className={`w-4 h-4 ${saving ? 'animate-pulse' : ''}`} />
                  {saving ? 'Plant…' : 'Zum Termin planen'}
                </button>
              )
            ) : editing.status === 'scheduled' ? (
              <button type="button" className="btn-primary text-sm flex items-center gap-2" disabled={saving} onClick={planCampaign}>
                <Calendar className="w-4 h-4" />
                Planung aktualisieren
              </button>
            ) : (
              <button
                type="button"
                className="btn-secondary text-sm flex items-center gap-2 border-red-500/50 text-red-200 hover:bg-red-500/10"
                disabled={saving}
                onClick={() => stopCampaign(editing.id)}
              >
                <Pause className="w-4 h-4" />
                {saving ? 'Stoppt…' : (
                  (editing.stats?.pending ?? 0) > 0
                    ? `Stoppen (${editing.stats?.pending} geplant)`
                    : 'Stoppen'
                )}
              </button>
            )}
          </div>
        </div>

        {message && (
          <KeynoteHint
            id="campaign-status"
            variant={statusHintVariant(message)}
            onDismiss={() => setMessage('')}
          >
            {message}
          </KeynoteHint>
        )}

        {editing.status !== 'active' && (
          <div className="fancy-card p-4 sm:p-5 space-y-3 border-brand-500/15">
            <p className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">Start</p>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                className={`text-sm px-4 py-2 rounded-lg border ${
                  launchMode === 'now'
                    ? 'border-brand-500/50 bg-brand-500/10 text-brand-200'
                    : 'border-slate-800 text-slate-500'
                }`}
                onClick={() => setLaunchMode('now')}
              >
                Sofort
              </button>
              <button
                type="button"
                className={`text-sm px-4 py-2 rounded-lg border flex items-center gap-2 ${
                  launchMode === 'schedule'
                    ? 'border-brand-500/50 bg-brand-500/10 text-brand-200'
                    : 'border-slate-800 text-slate-500'
                }`}
                onClick={() => setLaunchMode('schedule')}
              >
                <Calendar className="w-4 h-4" />
                Geplant (Kalender)
              </button>
            </div>
            {launchMode === 'schedule' && (
              <ScheduleDateTimePicker value={scheduledAt} onChange={setScheduledAt} />
            )}
          </div>
        )}

        <input
          className="input text-lg font-semibold"
          value={editing.name}
          onChange={e => setEditing({ ...editing, name: e.target.value })}
        />

        {editing.status === 'active' && (editing.stats?.pending ?? 0) > 0 && (
          <KeynoteHint
            variant="error"
            storageKey={`campaign-queue-warn-${editing.id}`}
            title="Warteschlange aktiv"
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span className="flex-1 min-w-0">
                <strong>{editing.stats?.pending}</strong> E-Mails noch in der Warteschlange — jetzt stoppen,
                sonst werden sie weiter versendet.
              </span>
              <button
                type="button"
                className="btn-secondary text-sm border-red-500/50 shrink-0"
                disabled={saving}
                onClick={() => stopCampaign(editing.id)}
              >
                Alles stoppen
              </button>
            </div>
          </KeynoteHint>
        )}

        <CampaignAudiencePicker
          selectedLeadIds={selectedLeadIds}
          onSelectedLeadIdsChange={setSelectedLeadIds}
        />

        <CampaignSequenceWorkspace
          steps={steps}
          activeStep={activeStep}
          onActiveStepChange={setActiveStep}
          onAddStep={addStep}
          onRemoveStep={removeStep}
          currentStep={currentStep}
          onUpdateStep={updateStep}
          windowStart={windowStart}
          windowEnd={windowEnd}
          maxPerDay={maxPerDay}
          onWindowStart={setWindowStart}
          onWindowEnd={setWindowEnd}
          onMaxPerDay={setMaxPerDay}
          senders={senders}
          selectedSenderIds={selectedSenderIds}
          onSenderIdsChange={setSelectedSenderIds}
          onOpenSenders={() => setView('senders')}
          leadSearch={leadSearch}
          onLeadSearch={searchPreviewLead}
          previewLead={previewLead}
          previewRecipients={audienceLeads}
          onPreviewLeadChange={id => {
            const lead = audienceLeads.find(l => l.id === id)
            if (lead) setPreviewLead(lead)
          }}
          preview={preview}
          previewError={previewError}
          salutationBadge={salutationBadge}
        />
      </div>
      </AppAbstractBackdrop>
    )
  }

  return (
    <AppAbstractBackdrop variant="whisper" className="fancy-fade-in hub-surface campaigns-hub">
    <div className="space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4">
        <div className="min-w-0">
          <div className="keynote-kicker mb-2">
            <Send className="w-4 h-4" />
            Outreach
          </div>
          <h2 className="keynote-title">
            E-Mail <span className="keynote-accent">Kampagnen</span>
          </h2>
          <p className="keynote-subtitle max-w-xl">
            Multi-Account-Sequenzen mit korrekter Anrede — skaliert auf tausende Mails pro Tag.
          </p>
        </div>
        <div className="flex flex-wrap items-center justify-end gap-2 shrink-0">
          <OutreachAccountSwitcher
            senders={senders}
            activeSender={activeSender}
            onSelect={handleOutreachAccountSelect}
            onOpenAccountSettings={openAccountSettings}
            onEditAccount={activeSender ? openAccountSettings : undefined}
            compact
          />
          <button
            type="button"
            className="btn-secondary text-sm font-semibold inline-flex items-center gap-2 shrink-0 border-brand-500/30"
            onClick={() => setPlanAgentOpen(true)}
          >
            <Sparkles className="w-4 h-4 shrink-0 text-brand-400" />
            Kampagne planen
          </button>
          <button
            type="button"
            className="btn-primary text-sm font-semibold inline-flex items-center gap-2 shrink-0"
            onClick={openNew}
          >
            <Plus className="w-4 h-4 shrink-0" />
            Neue Kampagne
          </button>
        </div>
      </div>

      {planAgentOpen && (
        <CampaignPlanAgent
          open={planAgentOpen}
          onClose={() => setPlanAgentOpen(false)}
          onComplete={() => {
            setPlanAgentOpen(false)
            void load()
          }}
        />
      )}

      <div className="flex gap-2 border-b border-slate-800/80 pb-1">
        {([
          { id: 'campaigns' as const, label: 'Liste', icon: Layers },
          { id: 'calendar' as const, label: 'Kalender', icon: Calendar },
        ]).map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            className={`text-sm px-4 py-2 rounded-lg flex items-center gap-2 ${
              listTab === id ? 'bg-brand-500/15 text-brand-300' : 'text-slate-500 hover:text-slate-300'
            }`}
            onClick={() => setListTab(id)}
          >
            <Icon className="w-4 h-4" />
            {label}
          </button>
        ))}
      </div>

      {listTab === 'calendar' && (
        <CampaignMarketingCalendar
          campaigns={campaigns}
          onOpenCampaign={async id => {
            const c = campaigns.find(x => x.id === id) ?? await api.getEmailCampaign(id)
            await openEdit(c)
          }}
        />
      )}

      <div className="grid md:grid-cols-3 gap-4">
        {[
          { icon: Users, label: 'Zielgruppe', text: 'Leads mit E-Mail aus deiner DB' },
          { icon: Variable, label: 'Anrede', text: '{{anrede_komma}} — Herr / Frau / DHH automatisch' },
          { icon: Clock, label: 'Rotation', text: 'Viele Absender, Limits pro Tag' },
        ].map(({ icon: Icon, label, text }) => (
          <div key={label} className="fancy-card p-4">
            <Icon className="w-5 h-5 text-brand-400 mb-2" />
            <p className="font-medium text-sm">{label}</p>
            <p className="text-xs text-slate-500 mt-1">{text}</p>
          </div>
        ))}
      </div>

      {listTab === 'campaigns' && (
      <div className="fancy-card overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-800/80 flex justify-between items-center">
          <span className="font-semibold">Kampagnen</span>
          {loading && <span className="text-xs text-slate-500">Lädt…</span>}
        </div>
        {campaigns.length === 0 && !loading ? (
          <div className="p-12 text-center text-slate-500">
            <Mail className="w-12 h-12 mx-auto mb-4 opacity-20" />
            <p>Noch keine Kampagne — starte mit „Neue Kampagne“ oder „Kampagne planen“.</p>
          </div>
        ) : (
          <ul className="divide-y divide-slate-800/60">
            {campaigns.map(c => {
              const line = statsLine(c)
              return (
                <li key={c.id}>
                  <div className="campaign-list-row">
                    <button
                      type="button"
                      onClick={() => openPerformance(c)}
                      className="flex-1 min-w-0 flex items-center justify-between gap-4 text-left"
                    >
                      <div className="min-w-0">
                        <p className="text-[15px] font-medium text-slate-100 truncate">{c.name}</p>
                        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 mt-2 text-xs text-slate-500">
                          <span className="inline-flex items-center gap-1.5">
                            <Layers className="w-3.5 h-3.5 opacity-45" strokeWidth={1.75} />
                            {c.steps.length} Runden
                          </span>
                          <span className="inline-flex items-center gap-1.5">
                            <Clock className="w-3.5 h-3.5 opacity-45" strokeWidth={1.75} />
                            max {c.max_per_day}/Tag
                          </span>
                          {line && (
                            <span className="inline-flex items-center gap-1.5 text-slate-400/90">
                              <BarChart3 className="w-3.5 h-3.5 opacity-45" strokeWidth={1.75} />
                              {line}
                            </span>
                          )}
                          {(c.stats?.pending ?? 0) > 0 && (
                            <span className="inline-flex items-center gap-1.5 text-amber-400/80">
                              <Hourglass className="w-3.5 h-3.5 opacity-60" strokeWidth={1.75} />
                              {c.stats?.pending} wartend
                            </span>
                          )}
                        </div>
                      </div>
                      <div className="flex items-center gap-3 shrink-0">
                        <span
                          className={`badge ${
                            c.status === 'active'
                              ? 'bg-emerald-500/20 text-emerald-300'
                              : c.status === 'scheduled'
                                ? 'bg-brand-500/15 text-brand-200'
                              : c.status === 'paused'
                                ? 'bg-amber-500/15 text-amber-200/90'
                                : 'bg-slate-800 text-slate-400'
                          }`}
                        >
                          {statusLabel(c.status)}
                        </span>
                        {c.scheduled_start_at && (
                          <span className="text-[10px] text-slate-500">
                            {new Date(c.scheduled_start_at).toLocaleString('de-DE', {
                              day: '2-digit',
                              month: '2-digit',
                              hour: '2-digit',
                              minute: '2-digit',
                            })}
                          </span>
                        )}
                        <ChevronRight className="w-4 h-4 text-slate-600 opacity-70" />
                      </div>
                    </button>

                    {c.status === 'active' && (c.stats?.pending ?? 0) > 0 && (
                      <button
                        type="button"
                        className="btn-secondary text-xs px-3 py-2 shrink-0 text-red-200/90 border-red-500/35"
                        onClick={e => {
                          e.stopPropagation()
                          stopCampaign(c.id)
                        }}
                      >
                        Stoppen ({c.stats?.pending})
                      </button>
                    )}

                    <div className="campaign-row-actions">
                      <button
                        type="button"
                        title="Kampagne bearbeiten"
                        className="campaign-icon-btn"
                        onClick={e => {
                          e.stopPropagation()
                          openEdit(c)
                        }}
                      >
                        <Pencil className="w-3.5 h-3.5" strokeWidth={1.75} />
                      </button>
                      <button
                        type="button"
                        title="Kampagne löschen"
                        className="campaign-icon-btn campaign-icon-btn--danger"
                        onClick={e => {
                          e.stopPropagation()
                          void deleteCampaign(c)
                        }}
                      >
                        <X className="w-3.5 h-3.5" strokeWidth={1.75} />
                      </button>
                    </div>
                  </div>
                </li>
              )
            })}
          </ul>
        )}
      </div>
      )}
    </div>
    </AppAbstractBackdrop>
  )
}
