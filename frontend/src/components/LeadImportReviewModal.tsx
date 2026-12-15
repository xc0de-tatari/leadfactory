import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  AlertTriangle, Archive, Check, Loader2, Sparkles, Trash2, Users, X,
} from 'lucide-react'
import { api } from '../lib/api'
import { notifyApiError, notifySuccess } from '../lib/notify'
import type {
  ImportReviewAction,
  ImportReviewTask,
  LeadImportAnalyzeResult,
  LeadImportReviewContext,
} from '../lib/leadImport'

type TaskState = 'pending' | 'done' | 'skipped'

type Props = {
  open: boolean
  context: LeadImportReviewContext | null
  onClose: () => void
  onDone: (result: { groupName?: string; assignedCount: number }) => void
}

const ACTION_LABELS: Record<ImportReviewAction, { run: string; icon: typeof Sparkles }> = {
  remove_duplicates_batch: { run: 'Duplikate bereinigen', icon: Users },
  archive_without_email: { run: 'Archivieren', icon: Archive },
  delete_without_email: { run: 'Löschen', icon: Trash2 },
}

const EMAIL_TASKS: ImportReviewAction[] = [
  'archive_without_email',
  'delete_without_email',
]

export default function LeadImportReviewModal({ open, context, onClose, onDone }: Props) {
  const [analyze, setAnalyze] = useState<LeadImportAnalyzeResult | null>(null)
  const [leadIds, setLeadIds] = useState<number[]>([])
  const [loading, setLoading] = useState(false)
  const [busyAction, setBusyAction] = useState<ImportReviewAction | null>(null)
  const [finalizing, setFinalizing] = useState(false)
  const [taskStates, setTaskStates] = useState<Record<string, TaskState>>({})

  const refresh = useCallback(async (ids: number[]) => {
    if (!ids.length) {
      setAnalyze({
        lead_count: 0,
        active_lead_ids: [],
        without_email_ids: [],
        duplicate_groups: [],
        duplicate_count: 0,
        tasks: [],
      })
      setLeadIds([])
      return
    }
    setLoading(true)
    try {
      const data = await api.analyzeLeadImportBatch(ids)
      setAnalyze(data)
      setLeadIds(data.active_lead_ids)
      setTaskStates(prev => {
        const next = { ...prev }
        for (const t of data.tasks) {
          if (!(t.id in next)) next[t.id] = 'pending'
        }
        for (const key of Object.keys(next)) {
          if (!data.tasks.some(t => t.id === key)) delete next[key]
        }
        return next
      })
    } catch (e) {
      notifyApiError(e, 'Analyse fehlgeschlagen')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (!open || !context) return
    setTaskStates({})
    setAnalyze(null)
    setLeadIds(context.leadIds)
    void refresh(context.leadIds)
  }, [open, context, refresh])

  const tasks = analyze?.tasks ?? []

  const allTasksResolved = useMemo(() => {
    if (!tasks.length) return true
    return tasks.every(t => {
      const st = taskStates[t.id]
      return st === 'done' || st === 'skipped'
    })
  }, [tasks, taskStates])

  const fileNotes = useMemo(() => {
    if (!context) return []
    const notes: string[] = []
    if (context.skipped > 0) notes.push(`${context.skipped} Zeile(n) ohne Firmenname`)
    if (context.duplicates_skipped > 0) {
      notes.push(`${context.duplicates_skipped} Duplikat(e) bereits beim Import übersprungen`)
    }
    if (context.invalid_email_skipped > 0) {
      notes.push(`${context.invalid_email_skipped} ungültige E-Mail(s) in der Datei`)
    }
    return notes
  }, [context])

  const markTask = (id: string, state: TaskState) => {
    setTaskStates(prev => {
      const next = { ...prev, [id]: state }
      if (EMAIL_TASKS.includes(id as ImportReviewAction)) {
        for (const other of EMAIL_TASKS) {
          if (other !== id && next[other] === 'pending' && state === 'done') {
            next[other] = 'skipped'
          }
        }
      }
      return next
    })
  }

  const runTask = async (task: ImportReviewTask) => {
    if (!leadIds.length) return
    setBusyAction(task.id)
    try {
      const res = await api.applyLeadImportReview(leadIds, task.id)
      setLeadIds(res.remaining_lead_ids)
      markTask(task.id, 'done')
      const detail =
        task.id === 'remove_duplicates_batch' && res.removed != null
          ? `${res.removed} Duplikat(e) entfernt`
          : `${res.affected} Lead(s) bearbeitet`
      notifySuccess(detail)
      await refresh(res.remaining_lead_ids)
    } catch (e) {
      notifyApiError(e, 'Aufgabe fehlgeschlagen')
    } finally {
      setBusyAction(null)
    }
  }

  const finalize = async () => {
    if (!context || !allTasksResolved) return
    if (!leadIds.length) {
      notifySuccess('Keine Leads übrig — Import abgeschlossen.')
      onDone({ assignedCount: 0 })
      onClose()
      return
    }
    setFinalizing(true)
    try {
      const res = await api.finalizeLeadImport({
        lead_ids: leadIds,
        destination: context.destination,
        group_id: context.groupId,
        group_name: context.groupName,
      })
      const msg = res.group_name
        ? `${res.assigned_count} Lead(s) in „${res.group_name}“ gelegt.`
        : `${res.assigned_count} Lead(s) bereit in der Datenbank.`
      notifySuccess(msg)
      onDone({ groupName: res.group_name ?? undefined, assignedCount: res.assigned_count })
      onClose()
    } catch (e) {
      notifyApiError(e, 'Zuordnung fehlgeschlagen')
    } finally {
      setFinalizing(false)
    }
  }

  if (!open || !context) return null

  const needsGroup = context.destination !== 'all'
  const groupLabel =
    context.destination === 'new_group'
      ? `Neue Gruppe „${context.groupName ?? ''}"`
      : context.groupName
        ? `Ordner „${context.groupName}"`
        : 'Ordner'

  const finalizeLabel = needsGroup
    ? `In ${groupLabel} legen`
    : 'Import abschließen'

  return (
    <div className="onboarding-overlay import-review-overlay" role="dialog" aria-modal="true">
      <button type="button" className="onboarding-backdrop" aria-label="Schließen" onClick={onClose} />
      <div className="fancy-card onboarding-panel import-review-panel home-agent-panel max-w-xl w-full">
        <div className="flex items-start justify-between gap-3 mb-4">
          <div>
            <p className="text-[10px] uppercase tracking-widest text-brand-400/90 font-semibold flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5" />
              KI-Import-Assistent
            </p>
            <h3 className="text-lg font-semibold text-slate-100">Daten prüfen & aufräumen</h3>
            <p className="text-[11px] text-slate-500 mt-1">
              {context.imported} Lead(s) importiert
              {needsGroup ? ' — Zuordnung zum Ordner folgt nach den Aufgaben.' : '.'}
            </p>
          </div>
          <button
            type="button"
            className="p-2 rounded-lg hover:bg-slate-800 text-slate-500"
            onClick={onClose}
            aria-label="Schließen"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="home-agent-bubble mb-4">
          <p className="text-sm text-slate-200 leading-relaxed">
            Ich habe deinen Upload analysiert. Erledige die Vorschläge unten — erst danach
            {needsGroup ? ` lege ich die verbleibenden Leads in ${groupLabel}.` : ' ist der Import abgeschlossen.'}
          </p>
          {fileNotes.length > 0 && (
            <ul className="mt-3 space-y-1 text-[11px] text-slate-500">
              {fileNotes.map(note => (
                <li key={note} className="flex items-start gap-2">
                  <AlertTriangle className="w-3.5 h-3.5 text-amber-400/80 shrink-0 mt-0.5" />
                  {note}
                </li>
              ))}
            </ul>
          )}
        </div>

        {loading && !analyze ? (
          <div className="flex items-center justify-center gap-2 py-10 text-slate-400 text-sm">
            <Loader2 className="w-5 h-5 animate-spin" />
            Analysiere Import …
          </div>
        ) : (
          <>
            {leadIds.length > 0 && (
              <p className="text-xs text-slate-500 mb-3 tabular-nums">
                Aktuell {leadIds.length} Lead(s) in diesem Batch
              </p>
            )}

            {tasks.length === 0 && !loading ? (
              <div className="p-4 rounded-xl border border-emerald-500/20 bg-emerald-500/5 text-sm text-emerald-100/90 mb-4">
                <Check className="w-4 h-4 inline mr-2 text-emerald-400" />
                Keine Aufräum-Aufgaben nötig — sieht gut aus.
              </div>
            ) : (
              <ul className="space-y-3 mb-5 max-h-[min(42vh,320px)] overflow-y-auto pr-1">
                {tasks.map(task => {
                  const st = taskStates[task.id] ?? 'pending'
                  const Icon = ACTION_LABELS[task.id].icon
                  const isBusy = busyAction === task.id
                  return (
                    <li
                      key={task.id}
                      className={`p-4 rounded-xl border text-sm ${
                        st === 'done'
                          ? 'border-emerald-500/25 bg-emerald-500/5'
                          : st === 'skipped'
                            ? 'border-slate-800/60 bg-slate-950/40 opacity-60'
                            : task.severity === 'warning'
                              ? 'border-amber-500/20 bg-amber-500/[0.04]'
                              : 'border-slate-800/70 bg-slate-950/50'
                      }`}
                    >
                      <div className="flex items-start gap-3">
                        <Icon className={`w-4 h-4 shrink-0 mt-0.5 ${
                          st === 'done' ? 'text-emerald-400' : 'text-brand-400/80'
                        }`} />
                        <div className="flex-1 min-w-0">
                          <p className="font-medium text-slate-100">{task.title}</p>
                          <p className="text-[11px] text-slate-500 mt-1 leading-relaxed">{task.description}</p>
                          {st === 'done' && (
                            <p className="text-[10px] text-emerald-400/90 mt-2 font-medium">Erledigt</p>
                          )}
                          {st === 'skipped' && (
                            <p className="text-[10px] text-slate-500 mt-2">Übersprungen</p>
                          )}
                          {st === 'pending' && (
                            <div className="flex flex-wrap gap-2 mt-3">
                              <button
                                type="button"
                                className="btn-primary text-xs py-1.5 px-3"
                                disabled={!!busyAction || !leadIds.length}
                                onClick={() => void runTask(task)}
                              >
                                {isBusy ? (
                                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                                ) : (
                                  ACTION_LABELS[task.id].run
                                )}
                              </button>
                              <button
                                type="button"
                                className="btn-secondary text-xs py-1.5 px-3"
                                disabled={!!busyAction}
                                onClick={() => markTask(task.id, 'skipped')}
                              >
                                Überspringen
                              </button>
                            </div>
                          )}
                        </div>
                      </div>
                    </li>
                  )
                })}
              </ul>
            )}

            <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-800/60">
              <p className="text-[11px] text-slate-500">
                {!allTasksResolved
                  ? 'Bitte alle Aufgaben erledigen oder überspringen.'
                  : needsGroup
                    ? 'Bereit für die Ordner-Zuordnung.'
                    : 'Bereit zum Abschluss.'}
              </p>
              <button
                type="button"
                className="btn-primary text-sm"
                disabled={!allTasksResolved || finalizing}
                onClick={() => void finalize()}
              >
                {finalizing ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  finalizeLabel
                )}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
