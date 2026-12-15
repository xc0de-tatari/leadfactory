import type { EmailSender } from './api'

const STORAGE_KEY = 'lf-outreach-active-sender-id'

export function getStoredActiveSenderId(): number | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    const id = Number(raw)
    return Number.isFinite(id) && id > 0 ? id : null
  } catch {
    return null
  }
}

export function setStoredActiveSenderId(id: number | null): void {
  try {
    if (id == null) localStorage.removeItem(STORAGE_KEY)
    else localStorage.setItem(STORAGE_KEY, String(id))
  } catch {
    /* ignore */
  }
}

export function resolveActiveSender(
  senders: EmailSender[],
  preferredId?: number | null,
): EmailSender | null {
  const active = senders.filter(s => s.is_active !== false)
  if (!active.length) return null

  const pick = (id: number | null | undefined) =>
    id != null ? active.find(s => s.id === id) ?? null : null

  return (
    pick(preferredId)
    ?? pick(getStoredActiveSenderId())
    ?? active[0]
  )
}

export const OUTREACH_PANEL_DOMAINS = 'domains' as const
export const outreachSenderOptionValue = (id: number) => `sender:${id}`

export function parseOutreachSelectValue(
  value: string,
): { panel: 'account'; senderId: number } | { panel: 'domains' } {
  if (value === OUTREACH_PANEL_DOMAINS) return { panel: 'domains' }
  const m = /^sender:(\d+)$/.exec(value)
  if (m) return { panel: 'account', senderId: Number(m[1]) }
  return { panel: 'domains' }
}
