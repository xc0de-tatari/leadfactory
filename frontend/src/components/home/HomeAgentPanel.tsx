import { useEffect, useState } from 'react'
import ScheduleDateTimePicker, { initialScheduleLocal } from '../ScheduleDateTimePicker'
import {
  ArrowRight, Check, Loader2, Sparkles, X,
} from 'lucide-react'
import { api } from '../../lib/api'
import { notifyApiError, notifySuccess } from '../../lib/notify'
import { formatSchedulePreview } from '../ScheduleDateTimePicker'
import type { AgentSession, AgentStepUI } from '../../lib/homeAgent'

type Props = {
  session: AgentSession
  openaiConfigured: boolean
  onUpdate: (s: AgentSession) => void
  onClose: () => void
  /** Eingebettet in home-joystick-card — ohne zweite fancy-card-Hülle. */
  embedded?: boolean
}

export default function HomeAgentPanel({
  session,
  openaiConfigured,
  onUpdate,
  onClose,
  embedded = false,
}: Props) {
  const [busy, setBusy] = useState(false)
  const [draft, setDraft] = useState<Record<string, string>>({})
  const ui = session.ui

  useEffect(() => {
    if (ui.type !== 'ask') return
    const next: Record<string, string> = { ...draft }
    for (const f of ui.fields) {
      if (f.input_type === 'datetime' && !next[f.key]) {
        const fromSlot = String(session.slots[f.key] ?? '')
        next[f.key] = fromSlot || initialScheduleLocal(24)
      }
    }
    setDraft(next)
  }, [session.step_index, ui.type, session.task_id])

  const advance = async (payload: {
    field?: string
    value?: string
    values?: Record<string, string>
    confirmed?: boolean
    choice?: string
  }) => {
    setBusy(true)
    try {
      const next = await api.advanceHomeAgent(session.session_id, payload)
      onUpdate(next)
    } catch (e) {
      notifyApiError(e, 'Schritt fehlgeschlagen')
    } finally {
      setBusy(false)
    }
  }

  const activeTextareaKey = (uiStep: AgentStepUI): string | null => {
    const ta = uiStep.fields.find(f => f.input_type === 'textarea')
    return ta?.key ?? null
  }

  const polishBody = async (key: string) => {
    const text = draft[key] ?? String(session.slots[key] ?? '')
    if (!text.trim()) return
    setBusy(true)
    try {
      const res = await api.polishHomeAgentText(text, 'email')
      setDraft(d => ({ ...d, [key]: res.text }))
      notifySuccess(res.used_openai ? 'Text verfeinert' : 'Text verbessert')
    } catch (e) {
      notifyApiError(e, 'Verfeinerung fehlgeschlagen')
    } finally {
      setBusy(false)
    }
  }

  const renderInput = (uiStep: AgentStepUI) => {
    if (uiStep.type === 'confirm') {
      return (
        <div className="flex flex-wrap gap-2 mt-4">
          <button type="button" className="btn-primary text-sm" disabled={busy} onClick={() => advance({ confirmed: true })}>
            {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Check className="w-4 h-4" />}
            Ja, weiter
          </button>
          <button type="button" className="btn-secondary text-sm" disabled={busy} onClick={() => advance({ confirmed: false })}>
            Abbrechen
          </button>
        </div>
      )
    }

    if (uiStep.type === 'choice') {
      return (
        <div className="flex flex-col gap-2 mt-4">
          {uiStep.choices.map(c => (
            <button
              key={c}
              type="button"
              disabled={busy}
              className="home-choice-btn"
              onClick={() => advance({ choice: c })}
            >
              {c}
              <ArrowRight className="w-3.5 h-3.5 opacity-50" />
            </button>
          ))}
        </div>
      )
    }

    if (uiStep.type === 'ask') {
      return (
        <div className="mt-4 space-y-3">
          {uiStep.fields.map(f => (
            <div key={f.key}>
              <label className="text-xs text-slate-400 block mb-1">{f.label}</label>
              {f.input_type === 'datetime' ? (
                <>
                  <ScheduleDateTimePicker
                    value={draft[f.key] ?? initialScheduleLocal(24)}
                    onChange={v => setDraft(d => ({ ...d, [f.key]: v }))}
                  />
                  {(draft[f.key] ?? '') && (
                    <p className="text-[11px] text-brand-300/80 mt-2">
                      {formatSchedulePreview(draft[f.key])}
                    </p>
                  )}
                </>
              ) : f.input_type === 'textarea' ? (
                <textarea
                  className="input min-h-[120px] text-sm"
                  placeholder={f.placeholder ?? ''}
                  value={draft[f.key] ?? ''}
                  onChange={e => setDraft(d => ({ ...d, [f.key]: e.target.value }))}
                />
              ) : (
                <input
                  className="input text-sm"
                  placeholder={f.placeholder ?? ''}
                  value={draft[f.key] ?? ''}
                  onChange={e => setDraft(d => ({ ...d, [f.key]: e.target.value }))}
                />
              )}
            </div>
          ))}
          {session.task_id === 'campaign_setup' && activeTextareaKey(uiStep) && (
            <button
              type="button"
              className="btn-secondary text-xs inline-flex items-center gap-1"
              disabled={busy}
              onClick={() => {
                const k = activeTextareaKey(uiStep)
                if (k) void polishBody(k)
              }}
            >
              <Sparkles className="w-3.5 h-3.5" />
              Text verfeinern {openaiConfigured ? '(OpenAI)' : ''}
            </button>
          )}
          <button
            type="button"
            className="btn-primary text-sm w-full sm:w-auto"
            disabled={busy}
            onClick={() => {
              const dtField = uiStep.fields.find(f => f.input_type === 'datetime')
              if (dtField) {
                const raw = draft[dtField.key] ?? ''
                if (!raw) {
                  notifyApiError(new Error('Bitte Datum und Uhrzeit wählen.'), 'Kalender')
                  return
                }
                const when = new Date(raw)
                if (Number.isNaN(when.getTime()) || when.getTime() <= Date.now()) {
                  notifyApiError(new Error('Start muss in der Zukunft liegen.'), 'Kalender')
                  return
                }
              }
              if (uiStep.fields.length > 1) {
                const values: Record<string, string> = {}
                for (const f of uiStep.fields) {
                  values[f.key] = draft[f.key] ?? ''
                }
                void advance({ values })
                return
              }
              const f = uiStep.fields[0]
              const key = f?.key
              if (!key) return
              void advance({ field: key, value: draft[key] ?? '' })
            }}
          >
            {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : 'Weiter'}
          </button>
        </div>
      )
    }

    if (uiStep.type === 'result' || session.status !== 'active') {
      return (
        <div className="mt-4 p-4 rounded-xl bg-brand-500/5 border border-brand-500/15 text-sm text-slate-300 whitespace-pre-wrap">
          {uiStep.prompt.replace(/\*\*/g, '')}
        </div>
      )
    }

    return (
      <button type="button" className="btn-primary text-sm mt-4" disabled={busy} onClick={() => advance({ confirmed: true })}>
        Weiter
      </button>
    )
  }

  const progress = session.step_total > 0
    ? Math.min(100, Math.round(((session.step_index + 1) / session.step_total) * 100))
    : 0

  return (
    <div
      className={
        embedded
          ? 'home-agent-panel home-agent-panel--embedded flex flex-col flex-1 min-h-0'
          : 'fancy-card home-agent-panel p-5 sm:p-6'
      }
    >
      <div className="flex items-start justify-between gap-3 mb-4">
        <div>
          <p className="text-[10px] uppercase tracking-widest text-brand-400/90 font-semibold">KI-Joystick · aktiv</p>
          <h3 className="text-lg font-semibold text-slate-100">{session.task_title}</h3>
          {session.status === 'active' && session.step_total > 0 && (
            <p className="text-[11px] text-slate-500 mt-1 tabular-nums">
              Schritt {Math.min(session.step_index + 1, session.step_total)} von {session.step_total}
            </p>
          )}
        </div>
        <button type="button" className="p-2 rounded-lg hover:bg-slate-800 text-slate-500" onClick={onClose} aria-label="Schließen">
          <X className="w-4 h-4" />
        </button>
      </div>

      <div className="h-1 rounded-full bg-slate-800 overflow-hidden mb-5">
        <div className="h-full bg-gradient-to-r from-brand-600 to-brand-400 transition-all" style={{ width: `${progress}%` }} />
      </div>

      <div className="home-agent-bubble">
        <p className="text-sm text-slate-200 leading-relaxed whitespace-pre-wrap">{ui.prompt}</p>
        {ui.hint && <p className="text-[11px] text-slate-500 mt-2">{ui.hint}</p>}
      </div>

      {session.status === 'active' && renderInput(ui)}

      {(session.status === 'completed' || session.status === 'cancelled') && (
        <button type="button" className="btn-secondary text-sm mt-4" onClick={onClose}>
          Andere Aufgabe wählen
        </button>
      )}
    </div>
  )
}
