import { useCallback, useEffect, useState } from 'react'
import { Loader2, Sparkles, X } from 'lucide-react'
import { api } from '../../lib/api'
import { notifyApiError } from '../../lib/notify'
import type { AgentSession } from '../../lib/homeAgent'
import HomeAgentPanel from '../home/HomeAgentPanel'

type Props = {
  open: boolean
  onClose: () => void
  onComplete?: () => void
}

export default function CampaignPlanAgent({ open, onClose, onComplete }: Props) {
  const [session, setSession] = useState<AgentSession | null>(null)
  const [openaiOk, setOpenaiOk] = useState(false)
  const [starting, setStarting] = useState(false)

  const start = useCallback(async () => {
    setStarting(true)
    try {
      const tasks = await api.getHomeTasks()
      setOpenaiOk(tasks.openai_configured)
      const s = await api.startHomeAgent('campaign_setup')
      setSession(s)
    } catch (e) {
      notifyApiError(e, 'Kampagne planen')
      onClose()
    } finally {
      setStarting(false)
    }
  }, [onClose])

  useEffect(() => {
    if (open && !session) void start()
    if (!open) setSession(null)
  }, [open, session, start])

  const handleUpdate = (s: AgentSession) => {
    setSession(s)
    if (s.status === 'completed') {
      onComplete?.()
    }
  }

  if (!open) return null

  return (
    <div className="fancy-card border border-brand-500/20 p-0 overflow-hidden">
      <div className="flex items-center justify-between px-5 py-3 border-b border-slate-800/80 bg-brand-500/5">
        <div className="flex items-center gap-2 text-sm font-medium text-brand-200">
          <Sparkles className="w-4 h-4" />
          KI — Outreach-Kampagne planen
        </div>
        <button type="button" className="p-2 rounded-lg hover:bg-slate-800 text-slate-500" onClick={onClose}>
          <X className="w-4 h-4" />
        </button>
      </div>
      {starting && !session ? (
        <div className="p-8 flex justify-center">
          <Loader2 className="w-6 h-6 animate-spin text-brand-400" />
        </div>
      ) : session ? (
        <HomeAgentPanel
          session={session}
          openaiConfigured={openaiOk}
          onUpdate={handleUpdate}
          onClose={onClose}
        />
      ) : null}
    </div>
  )
}
