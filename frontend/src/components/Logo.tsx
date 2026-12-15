interface LogoProps {
  showTagline?: boolean
  size?: 'sm' | 'md'
}

export function LogoMark({ className = '' }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 48 48"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={`shrink-0 text-white ${className}`}
      aria-hidden="true"
    >
      {/* Intelligence hub */}
      <circle cx="24" cy="13" r="2.75" fill="currentColor" />
      <path
        d="M24 15.75V20.5"
        stroke="currentColor"
        strokeWidth="2.1"
        strokeLinecap="round"
      />

      {/* Factory stack → lead nodes */}
      <path
        d="M24 20.5H17.5M24 24.5H19M24 28.5H20.5"
        stroke="currentColor"
        strokeWidth="2.1"
        strokeLinecap="round"
        strokeOpacity="0.85"
      />
      <path
        d="M24 24.5H29.5M24 28.5L31 32.5"
        stroke="currentColor"
        strokeWidth="2.1"
        strokeLinecap="round"
      />

      <circle cx="14.5" cy="33.5" r="2.6" fill="currentColor" fillOpacity="0.88" />
      <circle cx="24" cy="33.5" r="2.9" fill="currentColor" />
      <circle cx="33.5" cy="33.5" r="2.6" fill="currentColor" fillOpacity="0.88" />

      {/* Scan arc – signal / intelligence */}
      <path
        d="M17.5 10.5C19.2 8.8 21.5 8 24 8C26.5 8 28.8 8.8 30.5 10.5"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeOpacity="0.55"
      />
    </svg>
  )
}

export default function Logo({ showTagline = true, size = 'md' }: LogoProps) {
  const markSize = size === 'sm' ? 'w-12 h-12' : 'w-16 h-16'
  const wordSize = size === 'sm' ? 'text-2xl' : 'text-3xl'

  return (
    <div className="flex items-center gap-1.5 select-none">
      <LogoMark className={markSize} />
      <div className="min-w-0">
        <div className={`logo-wordmark ${wordSize} flex items-baseline flex-wrap gap-x-1.5 gap-y-0`}>
          <span className="logo-lead">Lead</span>
          <span className="logo-factory">Factory</span>
          <span className="logo-de">DE</span>
        </div>
        {showTagline && (
          <p className="logo-tagline mt-0.5">
            B2B Lead Intelligence
          </p>
        )}
      </div>
    </div>
  )
}
