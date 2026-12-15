import { LEGAL_NAV } from '../legal/legalContent'

type Props = {
  className?: string
}

/** Impressum · Datenschutz · AGB — Muster GmbH / example.com */
export default function LegalFooterLinks({ className = '' }: Props) {
  return (
    <p className={`legal-inline-links ${className}`.trim()}>
      {LEGAL_NAV.map((item, i) => (
        <span key={item.slug}>
          {i > 0 ? <span className="legal-inline-sep"> · </span> : null}
          <a href={item.href} className="legal-inline-link">
            {item.label}
          </a>
        </span>
      ))}
    </p>
  )
}
