/** Preise — synchron mit backend/app/billing/plans.py */

export type PlanFeatureBlock = {
  title: string
  headline: string
  detail: string
}

export type LandingPlan = {
  slug: string
  label: string
  priceEur: number
  discover: number
  bonusDiscover: number
  mails: number
  bonusMails: number
  users: number
  tagline: string
  featured?: boolean
  badge?: string
  pillars: PlanFeatureBlock[]
  platformFeatures: string[]
  cta: string
}

const PLATFORM_BASE = [
  'Lead Intelligence — Filter, Score, Kanal-Trennung',
  'Lead-Gruppierungen & Ordner für Kampagnen',
  'CSV- & Excel-Export mit allen aktiven Filtern',
  'CSV-/Excel-Import & Direct Collect (Domains)',
  'Impressum-Anreicherung (DE) — E-Mail, GF, HRB',
  'DSGVO-Felder: Rechtsgrundlage & Do-not-contact',
  'Multi-User Workspace & Team-Zugang',
]

export const LANDING_PLANS: LandingPlan[] = [
  {
    slug: 'starter',
    label: 'Starter',
    priceEur: 79,
    discover: 22,
    bonusDiscover: 10,
    mails: 5_500,
    bonusMails: 2_500,
    users: 1,
    tagline: 'Für Freelancer und selbstständigen Vertrieb',
    cta: 'Starter sichern',
    pillars: [
      {
        title: 'Discover',
        headline: '22 Läufe / Monat (+ 10 Bonus)',
        detail: 'Google Business & Direct — Branche, Region, Impressum in einem Lauf. Ideal für fokussierte Neukundensuche.',
      },
      {
        title: 'E-Mail & Sequenzen',
        headline: '5.500 Mails / Monat (+ 2.500 Bonus)',
        detail: 'Outreach-Kampagnen mit Zielgruppe aus deinen Leads, Absender-Rotation und geplantem Versand.',
      },
      {
        title: 'Sales Hub',
        headline: 'Pipeline & Anruf-Historie',
        detail: 'Stages, Tasks, Timeline — jeder Kontakt und jedes Ergebnis hängt am Lead, nicht in Excel.',
      },
    ],
    platformFeatures: [
      ...PLATFORM_BASE.slice(0, 5),
      '1 Nutzer im Workspace',
    ],
  },
  {
    slug: 'growth',
    label: 'Growth',
    priceEur: 149,
    discover: 50,
    bonusDiscover: 18,
    mails: 16_000,
    bonusMails: 8_000,
    users: 5,
    tagline: 'Das Rückgrat für wachsende Teams',
    featured: true,
    badge: 'Empfohlen',
    cta: 'Growth sichern',
    pillars: [
      {
        title: 'Discover',
        headline: '50 Läufe / Monat (+ 18 Bonus)',
        detail: 'Mehr Volumen für parallele Projekte — Handwerk München, Software NRW, Direct-Listen parallel.',
      },
      {
        title: 'E-Mail & Sequenzen',
        headline: '16.000 Mails / Monat (+ 8.000 Bonus)',
        detail: 'Sequenz-Schritte, Zielgruppe aus Filtern oder Ordnern, Performance & Antworten im gleichen Hub.',
      },
      {
        title: 'Sales Hub',
        headline: 'Team-Pipeline & Follow-ups',
        detail: 'Vertrieb und Marketing teilen eine Wahrheit — Stage, Anruf, Rückruf, Historie pro Lead.',
      },
      {
        title: 'KI-Joystick',
        headline: 'Agent automatisiert Workflows',
        detail: '„Discover, Ordner anlegen, Kampagne Freitag“ — der KI-Agent setzt um, du prüfst und gibst frei.',
      },
    ],
    platformFeatures: [
      ...PLATFORM_BASE,
      'KI-Joystick & Agent-Automatisierung',
      'Bis zu 5 Nutzer',
    ],
  },
  {
    slug: 'agency',
    label: 'Agency',
    priceEur: 289,
    discover: 110,
    bonusDiscover: 40,
    mails: 45_000,
    bonusMails: 20_000,
    users: 15,
    tagline: 'Volumen für Agenturen & Power-Teams',
    cta: 'Agency sichern',
    pillars: [
      {
        title: 'Discover',
        headline: '110 Läufe / Monat (+ 40 Bonus)',
        detail: 'Agentur-Tempo: mehrere Mandanten-Projekte, Deep Search mit Synonymen, Impressum on demand.',
      },
      {
        title: 'E-Mail & Sequenzen',
        headline: '45.000 Mails / Monat (+ 20.000 Bonus)',
        detail: 'Hohes Outreach-Volumen mit Absender-Pool, Signatur, Versandfenster und Inbound-Antworten.',
      },
      {
        title: 'Sales Hub',
        headline: 'Enterprise Pipeline',
        detail: 'Volle Vertriebshistorie für große Teams — qualifizieren, anrufen, nachfassen, abschließen.',
      },
      {
        title: 'KI & Automatisierung',
        headline: 'Joystick + Bulk-Workflows',
        detail: 'Wiederkehrende Abläufe per Agent: Discover, Gruppierung, Kampagnen-Vorbereitung — skalierbar.',
      },
    ],
    platformFeatures: [
      ...PLATFORM_BASE,
      'KI-Joystick · Agent-Sessions & Automatisierung',
      'Lead-Gruppierungen für Mandanten & Kampagnen',
      'Export/Import — CSV, Excel, Domain-Listen',
      'Bis zu 15 Nutzer im Team',
    ],
  },
]

export const PRICING_COPY = {
  kicker: 'Investition',
  title: 'Dein Workspace.',
  accent: 'Ein klarer Monatspreis.',
  lead: 'Monatlich wiederkehrende Zahlung inklusive Umsatzsteuer. Wähle das Kontingent und die Teamgröße, die zu deiner Arbeit passen.',
  valueProps: [
    'Freischaltung nach bestätigter Zahlung',
    'Bonus-Credits einmalig bei Aktivierung',
    'Ein Workspace — Discover, Sales, Outreach',
    'Monatlich kündbar · faire Inklusiv-Leistung',
  ],
  footnote:
    'Monatliches Abonnement über Stripe. Bonus-Credits einmalig bei Aktivierung; Monatskontingente erneuern sich zum Abrechnungsbeginn. Datenbankkäufe sind separat. E-Mail-Versand setzt einen eingerichteten Absender und dokumentierte Versandberechtigungen voraus.',
  compareNote: 'Keine zusätzliche Lizenz pro enthaltenem Teamplatz. Der genaue Preis wird vor der Zahlung angezeigt.',
  pillarsHeading: 'Was in jedem Plan steckt',
  platformHeading: 'Plattform inklusive',
}
