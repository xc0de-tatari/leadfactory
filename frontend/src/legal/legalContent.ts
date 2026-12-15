import { COMPANY } from './company'
import { SUBSCRIPTION_TERMS_PARAGRAPHS } from './subscriptionTerms'

export type LegalSection = {
  id?: string
  title: string
  paragraphs: string[]
  bullets?: string[]
}

export type LegalDocument = {
  slug: 'impressum' | 'datenschutz' | 'agb'
  title: string
  metaDescription: string
  intro?: string
  sections: LegalSection[]
}

export const LEGAL_DOCUMENTS: Record<LegalDocument['slug'], LegalDocument> = {
  impressum: {
    slug: 'impressum',
    title: 'Impressum',
    metaDescription: `Impressum ${COMPANY.productName} — ${COMPANY.legalName}, Frankfurt am Main.`,
    sections: [
      {
        title: 'Angaben gemäß § 5 TMG',
        paragraphs: [
          [
            COMPANY.legalName,
            COMPANY.address.building,
            COMPANY.address.street,
            `${COMPANY.address.zip} ${COMPANY.address.city}`,
            COMPANY.address.country,
          ].join('\n'),
          `Telefon: ${COMPANY.phone}\nE-Mail: ${COMPANY.email}`,
          `${COMPANY.productName} (${COMPANY.appSite}) ist ein SaaS-Produkt der ${COMPANY.legalName}. Weitere Informationen zum Unternehmen: ${COMPANY.corporateSite}`,
        ],
      },
      {
        title: 'Vertreten durch den Geschäftsführer',
        paragraphs: [COMPANY.managingDirector],
      },
      {
        title: 'Registereintrag',
        paragraphs: [
          `Handelsregister: ${COMPANY.hrb}`,
          `Registergericht: ${COMPANY.registerCourt}`,
          `Zuständiges Finanzamt: ${COMPANY.taxOffice}`,
        ],
      },
      {
        title: 'Haftung für Inhalte',
        paragraphs: [
          'Die Inhalte dieser Website wurden mit größtmöglicher Sorgfalt erstellt. Für die Richtigkeit, Vollständigkeit und Aktualität der Inhalte übernimmt die ' +
            COMPANY.legalName +
            ' jedoch keine Gewähr.',
        ],
      },
      {
        title: 'Urheberrecht',
        paragraphs: [
          'Alle Inhalte dieser Website, einschließlich Texte, Grafiken, Designs, Softwarebestandteile sowie die technische Infrastruktur, sind Eigentum der ' +
            COMPANY.legalName +
            ', sofern nicht anders gekennzeichnet.',
          'Eine Vervielfältigung oder Verwendung ist ohne ausdrückliche schriftliche Zustimmung nicht gestattet.',
        ],
      },
      {
        title: 'Streitschlichtung',
        paragraphs: [
          'Wir sind nicht bereit oder verpflichtet, an Streitbeilegungsverfahren vor einer Verbraucherschlichtungsstelle teilzunehmen.',
        ],
      },
    ],
  },

  datenschutz: {
    slug: 'datenschutz',
    title: 'Datenschutzerklärung',
    metaDescription: `Datenschutzerklärung ${COMPANY.productName} — Verarbeitung personenbezogener Daten im SaaS-Workspace.`,
    intro:
      'Mit der folgenden Datenschutzerklärung informieren wir Sie darüber, welche Arten personenbezogener Daten wir zu welchen Zwecken und in welchem Umfang verarbeiten, wenn Sie unsere Website nutzen, ein Konto bei LeadFactory anlegen oder den Dienst verwenden.',
    sections: [
      {
        title: 'Verantwortlicher',
        paragraphs: [
          COMPANY.legalName,
          COMPANY.address.street,
          `${COMPANY.address.zip} ${COMPANY.address.city}`,
          COMPANY.email,
        ],
      },
      {
        title: 'Hosting & technische Bereitstellung',
        paragraphs: [
          `Die Marketing-Website (${COMPANY.appSite}) wird als statische Webanwendung über Netlify bereitgestellt. Server-Logfiles können IP-Adresse, Zeitpunkt des Zugriffs und angeforderte URL enthalten — zur Sicherheit und Stabilität des Betriebs.`,
          'Die Anwendung (API, Hintergrundjobs) wird über Render (USA/EU je nach Region) betrieben. Die Datenbank und Authentifizierung laufen über Supabase (PostgreSQL, Auth). Verbindungen erfolgen verschlüsselt (TLS).',
        ],
      },
      {
        title: 'Konto, Workspace & Vertrag',
        paragraphs: [
          'Bei Registrierung und Nutzung von LeadFactory verarbeiten wir Daten, die für den Vertrag und den Betrieb erforderlich sind — z. B. E-Mail-Adresse, Anzeigename, Firmenname des Workspaces, Rolle im Team, Nutzungs- und Abrechnungsdaten (Plan, Kontingente).',
          'Rechtsgrundlage ist in der Regel Art. 6 Abs. 1 lit. b DSGVO (Vertragserfüllung) sowie lit. f DSGVO (berechtigtes Interesse an sicherem Betrieb und Missbrauchsprävention).',
        ],
      },
      {
        title: 'Zahlungsabwicklung',
        paragraphs: [
          'Bezahlung der Abonnements erfolgt über Stripe Payments Europe Ltd. Dabei werden Zahlungs- und Rechnungsdaten von Stripe verarbeitet. Wir erhalten von Stripe u. a. Kundenreferenz, Zahlungsstatus und begrenzte Abrechnungsmetadaten.',
          'Rechtsgrundlage: Art. 6 Abs. 1 lit. b DSGVO.',
        ],
      },
      {
        title: 'E-Mail-Versand & Kommunikation',
        paragraphs: [
          'Transaktionale E-Mails (z. B. Willkommensnachricht, Systemhinweise) können über Resend, Inc. versendet werden. Inhalte und Empfängeradresse stammen aus Ihrem Konto bzw. Ihrer Registrierung.',
          'Outreach-E-Mails, die Sie über LeadFactory an Ihre Leads versenden, werden im Auftrag Ihres Unternehmens versendet; Sie sind für Rechtsgrundlage, Inhalt und Empfängerauswahl verantwortlich.',
        ],
      },
      {
        title: 'Lead-Daten in Ihrem Workspace',
        paragraphs: [
          'Im Workspace speichern Sie Firmen- und Kontaktdaten (z. B. aus Google Business, Impressum-Scans, CSV-Import). Für diese Daten sind Sie in der Regel Verantwortlicher im Sinne der DSGVO; wir verarbeiten sie als Auftragsverarbeiter zur Bereitstellung der Plattform.',
          'Bei Bedarf schließen wir einen Auftragsverarbeitungsvertrag (AVV) gemäß Art. 28 DSGVO. Anfragen: ' + COMPANY.email,
        ],
      },
      {
        title: 'Drittanbieter & Schnittstellen',
        paragraphs: [
          'Zur Erbringung der Leistung können folgende Kategorien von Dienstleistern eingesetzt werden:',
        ],
        bullets: [
          'Google Places API — Firmensuche und -anreicherung (Discover)',
          'Impressum-/Website-Auswertung — technische Abrufe öffentlich zugänglicher Unternehmensangaben',
          'OpenAI (optional) — KI-gestützte Assistenzfunktionen, sofern im Workspace aktiviert',
          'Supabase — Datenbank, Authentifizierung, Speicherung',
        ],
      },
      {
        title: 'Analyse & Marketing (nur mit Einwilligung)',
        paragraphs: [
          'Sofern Sie zustimmen, können Analyse- und Marketing-Tools (z. B. Google Analytics, LinkedIn Insight Tag) auf der Website eingesetzt werden. Details und Widerruf erfolgen über Cookie-Einstellungen bzw. die jeweiligen Anbieter.',
          'Ohne Einwilligung setzen wir auf der LeadFactory-Website derzeit keine Tracking-Cookies für Marketing ein.',
        ],
      },
      {
        title: 'Kontakt- und Projektanfragen',
        paragraphs: [
          'Wenn Sie Formulare nutzen oder uns kontaktieren, verarbeiten wir die von Ihnen angegebenen Daten (z. B. Name, E-Mail, Unternehmen, Nachricht) zur Bearbeitung Ihrer Anfrage.',
        ],
      },
      {
        title: 'Betroffenenrechte',
        paragraphs: [
          'Sie haben das Recht auf Auskunft, Berichtigung, Löschung, Einschränkung der Verarbeitung, Datenübertragbarkeit und Widerspruch gegen die Verarbeitung Ihrer personenbezogenen Daten im Rahmen der gesetzlichen Vorgaben.',
          `Anfragen richten Sie bitte an ${COMPANY.email}.`,
        ],
      },
      {
        title: 'Speicherdauer',
        paragraphs: [
          'Personenbezogene Daten werden nur so lange gespeichert, wie es für den jeweiligen Zweck erforderlich ist oder gesetzliche Aufbewahrungsfristen bestehen. Nach Vertragsende werden Kontodaten nach Ablauf gesetzlicher Fristen gelöscht oder anonymisiert, sofern keine Aufbewahrungspflichten entgegenstehen.',
        ],
      },
    ],
  },

  agb: {
    slug: 'agb',
    title: 'Allgemeine Geschäftsbedingungen',
    metaDescription: `AGB ${COMPANY.productName} und Softwareentwicklung — ${COMPANY.legalName}.`,
    intro:
      'Diese Allgemeinen Geschäftsbedingungen gelten für Verträge mit der ' +
      COMPANY.legalName +
      '. Abschnitt 10 enthält die Bedingungen und Widerrufsbelehrung für den Datenbankkauf durch Unternehmen und Privatkunden.',
    sections: [
      {
        title: '1. Geltungsbereich',
        paragraphs: [
          'Diese Allgemeinen Geschäftsbedingungen gelten für alle Verträge zwischen der ' +
            COMPANY.legalName +
            ' und Unternehmern im Sinne des § 14 BGB über Softwareentwicklung, Beratung, White-Label-Infrastruktur, SaaS-Bereitstellung (LeadFactory) und verwandte Dienstleistungen. Für Software-Abonnements durch Verbraucher gelten die besonderen Bedingungen in Abschnitt 9; für Datenbankkäufe durch Verbraucher gelten ausschließlich die Bedingungen in Abschnitt 10 und die gesetzlichen Bestimmungen; die unternehmensbezogenen Haftungs- und Gerichtsstandsklauseln finden darauf keine Anwendung.',
        ],
      },
      {
        title: '2. Vertragsgegenstand',
        paragraphs: [
          'Gegenstand sind individuell vereinbarte Leistungen — z. B. Konzeption, Entwicklung, Integration, Betrieb oder Bereitstellung von Softwareplattformen (CRM, POS, TMS, SaaS, LeadFactory). Der konkrete Leistungsumfang ergibt sich aus Angebot, Bestellung, Lastenheft oder Vertrag.',
        ],
      },
      {
        title: '3. Leistungsumfang & Änderungen',
        paragraphs: [
          'Änderungen und Erweiterungen des Scope bedürfen der schriftlichen Vereinbarung. Meilensteine und Abnahmen werden projektbezogen dokumentiert.',
        ],
      },
      {
        title: '4. Mitwirkungspflichten',
        paragraphs: [
          'Der Auftraggeber stellt benötigte Informationen, Zugänge und Ansprechpartner rechtzeitig bereit. Verzögerungen durch fehlende Mitwirkung können Fristen verschieben.',
        ],
      },
      {
        title: '5. Vergütung',
        paragraphs: [
          'Vergütung richtet sich nach dem jeweiligen Angebot bzw. der zum Zeitpunkt der Bestellung gültigen Preisliste auf der Website. Sofern nicht anders vereinbart, sind Teilzahlungen nach Meilensteinen oder monatlich im Voraus fällig.',
        ],
      },
      {
        title: '6. Gewährleistung & Haftung',
        paragraphs: [
          'Es gelten die gesetzlichen Gewährleistungsrechte. Für leichte Fahrlässigkeit haftet die ' +
            COMPANY.legalName +
            ' nur bei Verletzung wesentlicher Vertragspflichten und begrenzt auf den vorhersehbaren Schaden.',
        ],
      },
      {
        title: '7. Datenschutz',
        paragraphs: [
          'Für die Verarbeitung personenbezogener Daten gelten unsere Datenschutzbestimmungen unter /datenschutz. Bei Auftragsverarbeitung wird ein AV-Vertrag geschlossen, sofern erforderlich.',
        ],
      },
      {
        title: '8. Schlussbestimmungen',
        paragraphs: [
          'Es gilt deutsches Recht. Gerichtsstand ist, soweit zulässig, Frankfurt am Main. Sollten einzelne Bestimmungen unwirksam sein, bleibt der Vertrag im Übrigen wirksam.',
        ],
      },
      {
        title: '9. Software-Abonnement für Unternehmen und Privatkunden',
        paragraphs: SUBSCRIPTION_TERMS_PARAGRAPHS,
      },
      {
        title: '10. Datenbankkauf für Unternehmen und Privatkunden',
        paragraphs: [
          `Vertragspartner ist ${COMPANY.legalName}, ${COMPANY.address.street}, ${COMPANY.address.zip} ${COMPANY.address.city}, ${COMPANY.email}, Telefon ${COMPANY.phone}.`,
          'Der Datenbank-Shop richtet sich auch an Verbraucher. Angeboten wird eine digitale CSV-Datei mit den vor der Zahlung angezeigten Filtern, Merkmalen und der angegebenen Datensatzanzahl. Alle Shop-Preise sind Gesamtpreise in Euro einschließlich anfallender Umsatzsteuer. Es fallen keine Versandkosten an. Der einmalige Datenbankkauf ist kein Abonnement.',
          'Die verbindliche Zahlung erfolgt im Stripe-Checkout. Die Bereitstellung erfolgt nach bestätigter Zahlung per Download-Link. Der Link ist 30 Tage gültig; speichern Sie die Datei innerhalb dieser Frist. Zur Nutzung ist eine Software erforderlich, die CSV-Dateien öffnen kann. Die gesetzlichen Rechte bei Mängeln bleiben unberührt.',
          'Der Kauf von Kontaktdaten stellt keine Einwilligung der aufgeführten Personen in Werbe-E-Mails dar. Die rechtliche Zulässigkeit der konkreten Verwendung ist gesondert zu prüfen.',
          'Widerrufsbelehrung für Verbraucher: Sie haben das Recht, binnen vierzehn Tagen ohne Angabe von Gründen diesen Vertrag zu widerrufen. Die Widerrufsfrist beträgt vierzehn Tage ab dem Tag des Vertragsabschlusses.',
          `Um Ihr Widerrufsrecht auszuüben, müssen Sie uns (${COMPANY.legalName}, ${COMPANY.address.street}, ${COMPANY.address.zip} ${COMPANY.address.city}, ${COMPANY.email}, Telefon ${COMPANY.phone}) mittels einer eindeutigen Erklärung (z. B. eines mit der Post versandten Briefs oder einer E-Mail) über Ihren Entschluss, diesen Vertrag zu widerrufen, informieren. Sie können dafür das nachstehende Muster-Widerrufsformular verwenden, das jedoch nicht vorgeschrieben ist. Zur Wahrung der Widerrufsfrist reicht es aus, dass Sie die Mitteilung vor Ablauf der Widerrufsfrist absenden.`,
          'Folgen des Widerrufs: Wenn Sie diesen Vertrag widerrufen, haben wir Ihnen alle Zahlungen, die wir von Ihnen erhalten haben, einschließlich der Lieferkosten (mit Ausnahme zusätzlicher Kosten durch eine von Ihnen gewählte andere als die günstigste angebotene Standardlieferung), unverzüglich und spätestens binnen vierzehn Tagen ab Eingang Ihres Widerrufs zurückzuzahlen. Wir verwenden dasselbe Zahlungsmittel wie bei der ursprünglichen Transaktion, sofern mit Ihnen nichts anderes ausdrücklich vereinbart wurde. Es werden Ihnen wegen dieser Rückzahlung keine Entgelte berechnet.',
          'Bei entgeltlichen digitalen Inhalten, die nicht auf einem körperlichen Datenträger geliefert werden, erlischt das Widerrufsrecht mit Beginn der Vertragserfüllung nur, wenn Sie zuvor ausdrücklich dem Beginn vor Ablauf der Widerrufsfrist zugestimmt, Ihre Kenntnis vom Verlust des Widerrufsrechts bestätigt haben und Ihnen eine Vertragsbestätigung gemäß § 312f BGB zur Verfügung gestellt wurde.',
          `Muster-Widerrufsformular (nur ausfüllen und zurücksenden, wenn Sie widerrufen möchten):\nAn ${COMPANY.legalName}, ${COMPANY.address.street}, ${COMPANY.address.zip} ${COMPANY.address.city}, ${COMPANY.email}\nHiermit widerrufe(n) ich/wir (*) den von mir/uns (*) abgeschlossenen Vertrag über den Kauf der folgenden Waren (*) / die Erbringung der folgenden Dienstleistung (*):\nBestellt am (*) / erhalten am (*):\nName des/der Verbraucher(s):\nAnschrift des/der Verbraucher(s):\nUnterschrift des/der Verbraucher(s) (nur bei Mitteilung auf Papier):\nDatum:\n(*) Unzutreffendes streichen.`,
        ],
      },
    ],
  },
}

export const LEGAL_NAV = [
  { slug: 'kuendigen' as const, label: 'Verträge hier kündigen', href: '/kuendigen' },
  { slug: 'impressum' as const, label: 'Impressum', href: '/impressum' },
  { slug: 'datenschutz' as const, label: 'Datenschutz', href: '/datenschutz' },
  { slug: 'agb' as const, label: 'AGB', href: '/agb' },
]

export function legalCanonical(slug: LegalDocument['slug']): string {
  return `${COMPANY.appSite}/${slug}`
}
