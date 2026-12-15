import { User } from 'lucide-react'
import { resolveAvatarUrl } from '../lib/api'

type Props = {
  displayName: string
  avatarUrl?: string | null
  onClick: () => void
  className?: string
}

function initials(name: string) {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase()
  return (parts[0]?.slice(0, 2) || '?').toUpperCase()
}

export default function WorkspaceProfileButton({
  displayName,
  avatarUrl,
  onClick,
  className = '',
}: Props) {
  const label = displayName.trim() || 'Profil'
  const src = resolveAvatarUrl(avatarUrl)

  return (
    <button
      type="button"
      onClick={onClick}
      className={`group relative shrink-0 rounded-full focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/60 ${className}`}
      title={`${label} · Einstellungen`}
      aria-label={`${label} · Einstellungen öffnen`}
    >
      {src ? (
        <img
          src={src}
          alt=""
          className="w-9 h-9 sm:w-10 sm:h-10 rounded-full object-cover ring-2 ring-slate-700/80 group-hover:ring-brand-500/50 transition-all"
        />
      ) : (
        <span className="w-9 h-9 sm:w-10 sm:h-10 rounded-full bg-gradient-to-br from-brand-600/40 to-slate-800 flex items-center justify-center text-xs sm:text-sm font-semibold text-brand-100 ring-2 ring-slate-700/80 group-hover:ring-brand-500/50 transition-all">
          {initials(label) !== '?' ? initials(label) : <User className="w-4 h-4 text-brand-300/90" />}
        </span>
      )}
      <span className="absolute -bottom-0.5 -right-0.5 w-3 h-3 rounded-full bg-brand-500 border-2 border-slate-950 opacity-0 group-hover:opacity-100 transition-opacity" />
    </button>
  )
}
