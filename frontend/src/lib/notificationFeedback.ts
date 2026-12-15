import { SalesNotification } from './api'

export type FeedbackOption = { id: string; label: string }

const TASK_OPTS: FeedbackOption[] = [
  { id: 'completed', label: 'Erledigt' },
  { id: 'rescheduled', label: 'Verschoben' },
  { id: 'cancelled', label: 'Abgebrochen' },
]

const CALL_OPTS: FeedbackOption[] = [
  { id: 'callback_done', label: 'Rückruf durchgeführt' },
  { id: 'completed', label: 'Erledigt' },
  { id: 'no_answer', label: 'Kein Ergebnis' },
  { id: 'rescheduled', label: 'Neuer Termin / Rückruf' },
]

const APPT_OPTS: FeedbackOption[] = [
  { id: 'held', label: 'Stattgefunden' },
  { id: 'no_show', label: 'Nicht erschienen' },
  { id: 'rescheduled', label: 'Verschoben' },
  { id: 'cancelled', label: 'Abgesagt' },
]

export function feedbackOptionsForNotification(n: SalesNotification): FeedbackOption[] {
  if (n.kind === 'call') return CALL_OPTS
  if (n.kind === 'appointment') return APPT_OPTS
  if (n.kind === 'task_created' || n.kind === 'task_due') return TASK_OPTS
  return [{ id: 'completed', label: 'Erledigt' }]
}
