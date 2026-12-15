import { Loader2 } from 'lucide-react'

/** Leichter Fallback beim Lazy-Laden von Hub-Tabs */
export default function TabContentSkeleton({ label = 'Wird geladen…' }: { label?: string }) {
  return (
    <div className="fancy-fade-in flex flex-col items-center justify-center py-20 gap-4" role="status" aria-live="polite">
      <div className="w-12 h-12 rounded-2xl border border-brand-500/25 bg-brand-500/10 flex items-center justify-center">
        <Loader2 className="w-6 h-6 text-brand-400 animate-spin" aria-hidden />
      </div>
      <p className="text-sm text-slate-500">{label}</p>
      <div className="flex gap-2 w-full max-w-md px-4">
        <div className="h-2 flex-1 rounded-full bg-slate-800/80 animate-pulse" />
        <div className="h-2 flex-1 rounded-full bg-slate-800/60 animate-pulse [animation-delay:120ms]" />
        <div className="h-2 flex-1 rounded-full bg-slate-800/40 animate-pulse [animation-delay:240ms]" />
      </div>
    </div>
  )
}
