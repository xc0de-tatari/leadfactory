import { useEffect, useRef, useState } from 'react'
import {
  ArrowLeft, ArrowRight, BookOpen, Check,
  Handshake, Home, ScanSearch, Send, Sparkles, Users, X, Zap,
} from 'lucide-react'
import {
  ONBOARDING_STEPS,
  setOnboardingComplete,
} from '../../lib/onboarding'
import type { AppTab } from '../../lib/homeAgent'

const ICONS = {
  sparkles: Sparkles,
  home: Home,
  joystick: Zap,
  discover: ScanSearch,
  leads: Users,
  sales: Handshake,
  outreach: Send,
  ready: Check,
}

type Props = {
  open: boolean
  userId?: string | null
  onClose: () => void
  onNavigate: (tab: AppTab) => void
  onStartTask?: (taskId: string) => void
}

export default function OnboardingGuide({
  open,
  userId,
  onClose,
  onNavigate,
  onStartTask,
}: Props) {
  const [step, setStep] = useState(0)
  const panelRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const previous = document.activeElement as HTMLElement | null
    panelRef.current?.focus()
    const keydown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault()
        setStep(0)
        onClose()
      }
      if (event.key !== 'Tab') return
      const items = panelRef.current?.querySelectorAll<HTMLElement>('button:not(:disabled), a[href], input, [tabindex="0"]')
      if (!items?.length) return
      const first = items[0], last = items[items.length - 1]
      if (event.shiftKey && (document.activeElement === first || document.activeElement === panelRef.current)) {
        event.preventDefault(); last.focus()
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault(); first.focus()
      }
    }
    document.addEventListener('keydown', keydown)
    return () => { document.removeEventListener('keydown', keydown); previous?.focus() }
  }, [open, onClose])

  if (!open) return null

  const current = ONBOARDING_STEPS[step]
  const Icon = ICONS[current.icon]
  const isLast = step >= ONBOARDING_STEPS.length - 1

  const finish = () => {
    setOnboardingComplete(userId)
    setStep(0)
    onClose()
  }

  const goNext = () => {
    if (isLast) {
      if (current.taskId && onStartTask) {
        onStartTask(current.taskId)
      } else if (current.tab) {
        onNavigate(current.tab)
      }
      finish()
      return
    }
    setStep(s => s + 1)
  }

  return (
    <div className="onboarding-overlay" role="dialog" aria-modal aria-labelledby="onboarding-title">
      <div className="onboarding-backdrop" onClick={finish} aria-hidden />
      <div className="onboarding-panel fancy-card" ref={panelRef} tabIndex={-1}>
        <div className="onboarding-panel-glow" aria-hidden />

        <header className="onboarding-header">
          <div className="onboarding-progress-dots">
            {ONBOARDING_STEPS.map((s, i) => (
              <button
                key={s.id}
                type="button"
                className={`onboarding-dot ${i === step ? 'onboarding-dot--active' : ''} ${i < step ? 'onboarding-dot--done' : ''}`}
                onClick={() => setStep(i)}
                aria-label={`Schritt ${i + 1}`}
                aria-current={i === step ? 'step' : undefined}
              />
            ))}
          </div>
          <button type="button" className="onboarding-close" onClick={finish} aria-label="Tour schließen">
            <X className="w-5 h-5" />
          </button>
        </header>

        <div className="onboarding-body">
          <div className="onboarding-icon-ring">
            <Icon className="w-8 h-8 text-brand-300" strokeWidth={1.5} />
          </div>
          <p className="onboarding-kicker">{current.kicker}</p>
          <h2 id="onboarding-title" className="onboarding-title">
            {current.title}
            <span className="onboarding-accent"> {current.accent}</span>
          </h2>
          <p className="onboarding-body-text">{current.body}</p>
          <ul className="onboarding-bullets">
            {current.bullets.map(b => (
              <li key={b}>
                <span className="onboarding-bullet-mark" />
                {b}
              </li>
            ))}
          </ul>
        </div>

        <footer className="onboarding-footer">
          <button
            type="button"
            className="btn-secondary text-sm"
            disabled={step === 0}
            onClick={() => setStep(s => Math.max(0, s - 1))}
          >
            <ArrowLeft className="w-4 h-4" />
            Zurück
          </button>
          <span className="text-[11px] text-slate-500 tabular-nums">
            {step + 1} / {ONBOARDING_STEPS.length}
          </span>
          <button type="button" className="btn-primary text-sm inline-flex items-center gap-2" onClick={goNext}>
            {isLast ? (
              <>
                <Sparkles className="w-4 h-4" />
                Loslegen
              </>
            ) : (
              <>
                Weiter
                <ArrowRight className="w-4 h-4" />
              </>
            )}
          </button>
        </footer>

        <button type="button" className="onboarding-skip" onClick={finish}>
          Überspringen
        </button>
      </div>
    </div>
  )
}

export function OnboardingTourButton({ onClick }: { onClick: () => void }) {
  return (
    <button type="button" className="onboarding-tour-btn" onClick={onClick}>
      <BookOpen className="w-4 h-4" />
      Tour
    </button>
  )
}
