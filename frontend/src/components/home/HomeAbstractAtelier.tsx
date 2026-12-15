import homeAbstractBanner from '../../assets/home-abstract-banner.jpg'

type Props = {
  /** Unten in der Joystick-Box fixiert — bleibt auch bei aktivem Playbook sichtbar. */
  pinned?: boolean
}

/** Edler Abstract-Streifen — LeadFactory Studio unter dem KI-Joystick. */
export default function HomeAbstractAtelier({ pinned = false }: Props) {
  return (
    <div className={`home-atelier${pinned ? ' home-atelier--pinned' : ''}`} aria-hidden>
      <img
        src={homeAbstractBanner}
        srcSet={`${homeAbstractBanner} 3648w`}
        sizes="(min-width: 1280px) 55vw, 100vw"
        alt=""
        className="home-atelier-img"
        loading="lazy"
        decoding="async"
        fetchPriority="low"
      />
      <div className="home-atelier-shine" />
      <div className="home-atelier-tint" />
      <div className="home-atelier-vignette" />
      <div className="home-atelier-caption">
        <span className="home-atelier-kicker">LeadFactory</span>
        <span className="home-atelier-line" />
        <span className="home-atelier-tag">Studio</span>
      </div>
    </div>
  )
}
