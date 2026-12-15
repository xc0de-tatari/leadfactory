import { useEffect } from 'react'
import { ArrowLeft, ChevronRight } from 'lucide-react'
import Logo from '../components/Logo'
import { companyFooterLine } from '../legal/company'
import { LEGAL_NAV, legalCanonical, type LegalDocument } from '../legal/legalContent'

const APP_LOGIN = '/app'

type Props = {
  doc: LegalDocument
}

function LegalParagraph({ text }: { text: string }) {
  const parts = text.split('\n')
  if (parts.length === 1) {
    return <p className="legal-p">{text}</p>
  }
  return (
    <p className="legal-p legal-p--pre">
      {parts.map((line, i) => (
        <span key={i}>
          {line}
          {i < parts.length - 1 ? <br /> : null}
        </span>
      ))}
    </p>
  )
}

export default function LegalDocumentPage({ doc }: Props) {
  useEffect(() => {
    document.title = `${doc.title} | LeadFactory`
    const meta = document.querySelector('meta[name="description"]')
    if (meta) meta.setAttribute('content', doc.metaDescription)
    let link = document.querySelector('link[rel="canonical"]') as HTMLLinkElement | null
    if (!link) {
      link = document.createElement('link')
      link.rel = 'canonical'
      document.head.appendChild(link)
    }
    link.href = legalCanonical(doc.slug)
  }, [doc])

  return (
    <div className="legal-page">
      <header className="legal-header">
        <div className="lp-container legal-header-inner">
          <a href="/" className="lp-nav-logo" aria-label="LeadFactory Startseite">
            <Logo showTagline={false} size="sm" />
          </a>
          <nav className="legal-header-nav" aria-label="Rechtliches">
            {LEGAL_NAV.map(item => (
              <a
                key={item.slug}
                href={item.href}
                className={item.slug === doc.slug ? 'legal-header-nav-link legal-header-nav-link--active' : 'legal-header-nav-link'}
              >
                {item.label}
              </a>
            ))}
          </nav>
        </div>
      </header>

      <main className="legal-main">
        <div className="lp-container legal-main-inner">
          <a href="/" className="legal-back">
            <ArrowLeft className="w-4 h-4" />
            Zur Startseite
          </a>

          <h1 className="legal-title">{doc.title}</h1>
          {doc.intro ? <p className="legal-intro">{doc.intro}</p> : null}

          <div className="legal-sections">
            {doc.sections.map(section => (
              <section key={section.title} className="legal-section">
                <h2 className="legal-section-title">{section.title}</h2>
                {section.paragraphs.map((para, i) => (
                  <LegalParagraph key={i} text={para} />
                ))}
                {section.bullets?.length ? (
                  <ul className="legal-list">
                    {section.bullets.map(item => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                ) : null}
              </section>
            ))}
          </div>

          <p className="legal-company-line">{companyFooterLine()}</p>
        </div>
      </main>

      <footer className="legal-footer">
        <div className="lp-container legal-footer-inner">
          <p className="legal-footer-copy">© {new Date().getFullYear()} LeadFactory · {companyFooterLine()}</p>
          <a href={APP_LOGIN} className="lp-footer-app-link">
            Zur App <ChevronRight className="w-4 h-4" />
          </a>
        </div>
      </footer>
    </div>
  )
}
