import { Job } from '../lib/api'
import { getJobProgressView } from '../lib/jobProgress'

export default function JobProgress({ job }: { job: Job }) {
  const view = getJobProgressView(job)

  if (!view && job.total > 0 && (job.status === 'running' || job.status === 'pending')) {
    const pct = Math.round((job.progress / job.total) * 100)
    return (
      <div className="min-w-[160px]">
        <p className="text-xs text-slate-400 mb-1">Verarbeitung</p>
        <div className="flex items-center gap-2">
          <div className="flex-1 bg-slate-800/80 rounded-full h-2 max-w-[140px] overflow-hidden">
            <div className="progress-bar h-full" style={{ width: `${pct}%` }} />
          </div>
          <span className="text-xs text-slate-500 font-medium tabular-nums">{job.progress}/{job.total}</span>
        </div>
      </div>
    )
  }

  if (!view) {
    return <span className="text-slate-500">–</span>
  }

  return (
    <div className="min-w-[180px] max-w-[220px]">
      <p className="text-xs font-medium text-brand-300/90 mb-0.5">{view.phaseTitle}</p>
      <p className="text-[11px] text-slate-500 leading-snug mb-1.5 line-clamp-2" title={view.detail}>
        {view.detail}
      </p>
      <div className="flex items-center gap-2">
        <div className="flex-1 bg-slate-800/80 rounded-full h-2 overflow-hidden">
          <div
            className={`h-full rounded-full ${view.indeterminate ? 'progress-bar-indeterminate' : 'progress-bar'}`}
            style={view.indeterminate ? undefined : { width: `${view.percent}%` }}
          />
        </div>
        {!view.indeterminate && (
          <span className="text-xs text-slate-500 font-medium tabular-nums shrink-0">{view.percent}%</span>
        )}
      </div>
    </div>
  )
}
