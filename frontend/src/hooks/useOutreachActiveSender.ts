import { useCallback, useEffect, useMemo, useState } from 'react'
import type { EmailSender } from '../lib/api'
import {
  getStoredActiveSenderId,
  resolveActiveSender,
  setStoredActiveSenderId,
} from '../lib/outreachActiveSender'

export function useOutreachActiveSender(senders: EmailSender[]) {
  const [activeSenderId, setActiveSenderId] = useState<number | null>(() =>
    getStoredActiveSenderId(),
  )

  const activeSender = useMemo(
    () => resolveActiveSender(senders, activeSenderId),
    [senders, activeSenderId],
  )

  useEffect(() => {
    const resolved = resolveActiveSender(senders, activeSenderId)
    if (resolved) {
      if (resolved.id !== activeSenderId) {
        setActiveSenderId(resolved.id)
        setStoredActiveSenderId(resolved.id)
      }
    } else {
      setActiveSenderId(null)
    }
  }, [senders, activeSenderId])

  const selectSender = useCallback((senderId: number) => {
    setActiveSenderId(senderId)
    setStoredActiveSenderId(senderId)
  }, [])

  return { activeSender, activeSenderId, selectSender }
}
