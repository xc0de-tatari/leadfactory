import { useState } from 'react'
import { Check, Inbox, PartyPopper, Sparkles, ThumbsDown, Trophy, X } from 'lucide-react'
import { PipelineLead } from '../lib/api'

const PIPELINE_STEPS = [
  { id: 'waiting', label: 'Gewartet', kind: 'waiting' as const },
  { id: 'qualified', label: 'Qualifiziert', kind: 'mid' as const },
  { id: 'contacted', label: 'Im Gespräch', kind: 'mid' as const },
  { id: 'converted', label: 'Gewonnen', kind: 'won' as const },
  { id: 'rejected', label: 'Verloren', kind: 'lost' as const },
] as const

type Props = {
  lead: PipelineLead
  onStageChange: (status: string) => Promise<void>
}

export default function SalesPipelineStageRail({ lead, onStageChange }: Props) {
  const [busy, setBusy] = useState<string | null>(null)
  const [celebrate, setCelebrate] = useState(false)

  const setStage = async (status: string, withCelebration = false) => {
    if (lead.status === status || busy) return
    setBusy(status)
    try {
      if (withCelebration) setCelebrate(true)
      await onStageChange(status)
      if (withCelebration) {
        window.setTimeout(() => setCelebrate(false), 2800)
      }
    } finally {
      setBusy(null)
    }
  }

  const isWon = lead.status === 'converted'
  const isLost = lead.status === 'rejected'

  const stepPassed = (stepId: string) => {
    if (stepId === 'waiting') {
      return ['qualified', 'contacted', 'converted', 'rejected'].includes(lead.status)
    }
    if (stepId === 'qualified') {
      return lead.status === 'contacted' || isWon || isLost
    }
    if (stepId === 'contacted') {
      return isWon || isLost
    }
    return false
  }

  const stepIcon = (step: (typeof PIPELINE_STEPS)[number], index: number) => {
    if (step.kind === 'waiting') return <Inbox className="w-3 h-3" />
    if (step.kind === 'won') return <Trophy className="w-3 h-3" />
    if (step.kind === 'lost') return <ThumbsDown className="w-3 h-3" />
    if (stepPassed(step.id) && lead.status !== step.id) {
      return <Check className="w-3 h-3" />
    }
    return index + 1
  }

  return (
    <section className="sales-pipeline-keynote relative overflow-hidden">
      {celebrate && (
        <div className="sales-celebration" aria-hidden>
          <div className="sales-confetti" />
          <div className="sales-celebration-content">
            <Trophy className="w-12 h-12 text-emerald-400" />
            <p className="text-lg font-bold text-white mt-2">Gewonnen!</p>
            <p className="text-sm text-emerald-200/80">{lead.company_name}</p>
          </div>
        </div>
      )}

      <div className="keynote-kicker mb-3">
        <Sparkles className="w-3.5 h-3.5" />
        Pipeline
      </div>

      <div className="sales-pipeline-track">
        {PIPELINE_STEPS.map((step, i) => {
          const active = lead.status === step.id
          const passed = stepPassed(step.id)
          const variant =
            step.kind === 'won'
              ? 'sales-pipeline-step-won'
              : step.kind === 'lost'
                ? 'sales-pipeline-step-lost'
                : ''

          return (
            <div key={step.id} className="flex items-center flex-1 min-w-0">
              <button
                type="button"
                disabled={!!busy}
                onClick={() => setStage(step.id, step.kind === 'won')}
                data-step={step.id}
                className={[
                  'sales-pipeline-step flex-1',
                  `sales-pipeline-step--${step.id}`,
                  variant,
                  active ? 'sales-pipeline-step-active' : '',
                  passed && !active ? 'sales-pipeline-step-done' : '',
                  active && step.kind === 'won' ? 'sales-pipeline-step-won-active' : '',
                  active && step.kind === 'lost' ? 'sales-pipeline-step-lost-active' : '',
                  busy === step.id ? 'sales-pipeline-step-busy' : '',
                ].filter(Boolean).join(' ')}
              >
                <span className="sales-pipeline-step-dot">{stepIcon(step, i)}</span>
                <span className="truncate">{step.label}</span>
              </button>
              {i < PIPELINE_STEPS.length - 1 && (
                <div
                  className={[
                    'sales-pipeline-connector',
                    `sales-pipeline-connector--${i}`,
                    passed || active || (i >= 2 && (isWon || isLost))
                      ? 'sales-pipeline-connector-on'
                      : '',
                  ].filter(Boolean).join(' ')}
                />
              )}
            </div>
          )
        })}
      </div>

      {isWon && (
        <p className="text-[10px] text-emerald-400/90 flex items-center gap-1 mt-3 justify-center">
          <PartyPopper className="w-3 h-3" />
          In der Gewonnen-Spalte
        </p>
      )}

      {(isWon || isLost) && (
        <button
          type="button"
          className="mt-3 w-full text-xs text-slate-500 hover:text-brand-300 flex items-center justify-center gap-1"
          disabled={!!busy}
          onClick={() => setStage('qualified')}
        >
          <X className="w-3 h-3" />
          Zurück in Qualifizierung
        </button>
      )}
    </section>
  )
}
