/** Enterprise Toast-Bus — global, ohne Provider-Zwang für api.ts */

export type ToastType = 'success' | 'error' | 'info' | 'warning'

export type ToastItem = {
  id: string
  type: ToastType
  message: string
  requestId?: string
  durationMs: number
}

type Listener = (items: ToastItem[]) => void

let items: ToastItem[] = []
const listeners = new Set<Listener>()

function emit() {
  listeners.forEach(fn => fn([...items]))
}

function push(type: ToastType, message: string, opts?: { requestId?: string; durationMs?: number }) {
  const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`
  items = [
    {
      id,
      type,
      message,
      requestId: opts?.requestId,
      durationMs: opts?.durationMs ?? (type === 'error' ? 8000 : 5000),
    },
    ...items,
  ].slice(0, 5)
  emit()
  window.setTimeout(() => dismiss(id), opts?.durationMs ?? (type === 'error' ? 8000 : 5000))
}

export function dismiss(id: string) {
  items = items.filter(t => t.id !== id)
  emit()
}

export function subscribe(fn: Listener): () => void {
  listeners.add(fn)
  fn([...items])
  return () => {
    listeners.delete(fn)
  }
}

export const toast = {
  success: (msg: string, opts?: { requestId?: string }) => push('success', msg, opts),
  error: (msg: string, opts?: { requestId?: string }) => push('error', msg, opts),
  info: (msg: string, opts?: { requestId?: string }) => push('info', msg, opts),
  warning: (msg: string, opts?: { requestId?: string }) => push('warning', msg, opts),
}

export class ApiError extends Error {
  code: string
  requestId?: string
  status: number

  constructor(message: string, opts: { code?: string; requestId?: string; status?: number } = {}) {
    super(message)
    this.name = 'ApiError'
    this.code = opts.code ?? 'api_error'
    this.requestId = opts.requestId
    this.status = opts.status ?? 0
  }
}
