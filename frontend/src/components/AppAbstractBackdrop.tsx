import type { ReactNode } from 'react'
import homeAbstractBanner from '../assets/home-abstract-banner.jpg'

export type AppAbstractVariant = 'whisper' | 'soft' | 'glow'

type Props = {
  children: ReactNode
  /** whisper = sehr dezent (Sales Hub), soft/glow etwas stärker */
  variant?: AppAbstractVariant
  className?: string
}

/**
 * Dezenter Abstract-Hintergrund (Landing-Hero-Bild + feines Grid).
 * Gleiches Asset wie Homepage, stark gedämpft für App-Oberflächen.
 */
export default function AppAbstractBackdrop({
  children,
  variant = 'whisper',
  className = '',
}: Props) {
  return (
    <div className={`app-abstract-shell app-abstract-shell--${variant} ${className}`.trim()}>
      <div className="app-abstract-bg" aria-hidden>
        <img
          src={homeAbstractBanner}
          alt=""
          className="app-abstract-img"
          loading="lazy"
          decoding="async"
          fetchPriority="low"
        />
        <div className="app-abstract-shine" />
        <div className="app-abstract-tint" />
        <div className="app-abstract-grid" />
        <div className="app-abstract-vignette" />
      </div>
      <div className="app-abstract-content">{children}</div>
    </div>
  )
}
