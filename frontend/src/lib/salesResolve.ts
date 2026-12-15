import { SalesNotification } from './api'

export type FeedbackOption = { id: string; label: string }

export type SalesResolveTarget = {
  title: string
  body?: string
  leadId: number
  leadName?: string
  kind: 'call' | 'task' | 'appointment' | 'notification'
  entityId?: number
  notificationId?: number
  done?: boolean
}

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

export function feedbackOptionsForTarget(target: SalesResolveTarget): FeedbackOption[] {
  if (target.kind === 'call' || target.kind === 'notification' && target.title.includes('Anruf')) {
    return CALL_OPTS
  }
  if (target.kind === 'appointment' || (target.kind === 'notification' && target.title.includes('Termin'))) {
    return APPT_OPTS
  }
  if (target.kind === 'task' || target.kind === 'notification') {
    return TASK_OPTS
  }
  return [{ id: 'completed', label: 'Erledigt' }]
}

export function targetFromNotification(n: SalesNotification): SalesResolveTarget {
  let kind: SalesResolveTarget['kind'] = 'notification'
  if (n.kind === 'call') kind = 'call'
  else if (n.kind === 'appointment') kind = 'appointment'
  else if (n.kind === 'task_created' || n.kind === 'task_due') kind = 'task'

  const entityId =
    kind === 'task' ? (n.payload?.task_id as number | undefined)
      : kind === 'appointment' ? (n.payload?.appointment_id as number | undefined)
        : kind === 'call' ? (n.payload?.activity_id as number | undefined)
          : undefined

  return {
    title: n.title,
    body: n.body ?? undefined,
    leadId: n.lead_id ?? 0,
    leadName: n.lead_company_name ?? undefined,
    kind,
    entityId: entityId ? Number(entityId) : undefined,
    notificationId: n.id,
    done: n.resolved ?? false,
  }
}

export function itemTypeForResolve(target: SalesResolveTarget): 'task' | 'appointment' | 'call' | null {
  if (target.kind === 'task') return 'task'
  if (target.kind === 'appointment') return 'appointment'
  if (target.kind === 'call') return 'call'
  if (target.kind === 'notification') {
    if (target.title.includes('Anruf')) return 'call'
    if (target.title.includes('Termin')) return 'appointment'
    if (target.entityId) return 'task'
  }
  return null
}
