import { isTransientConnectionError } from './api'
import { ApiError } from './toast'
import { toast } from './toast'

/** Enterprise: API-Fehler als Toast mit Request-ID anzeigen. */
export function notifyApiError(e: unknown, fallback = 'Ein Fehler ist aufgetreten') {
  if (e instanceof ApiError) {
    if (isTransientConnectionError(e)) {
      toast.error(
        e.message
          || 'Backend startet gerade — bitte 15–30 Sekunden warten. Du bleibst angemeldet.',
        { requestId: e.requestId },
      )
      return
    }
    toast.error(e.message, { requestId: e.requestId })
    return
  }
  if (e instanceof Error) {
    toast.error(e.message || fallback)
    return
  }
  toast.error(fallback)
}

export function notifyError(message: string, requestId?: string) {
  toast.error(message, { requestId })
}

export function notifySuccess(message: string) {
  toast.success(message)
}
