import type { LucideIcon } from 'lucide-react'
import {
  Building2, Handshake, Mail, ScanSearch, Send, Shield, Target, Users, Zap,
} from 'lucide-react'

/** Enterprise-Copy — Deal Maker. Du-Ansprache, konkret, ohne Buzzword-Nebel. */

export const LANDING_NAV = [
  { id: 'produkt', label: 'Plattform' },
  { id: 'datenbanken', label: 'Datenbanken' },
  { id: 'workflow', label: 'Ablauf' },
  { id: 'zielgruppen', label: 'Zielgruppen' },
  { id: 'vertrauen', label: 'Sicherheit' },
  { id: 'preise', label: 'Preise' },
  { id: 'faq', label: 'FAQ' },
] as const

export const PILLARS: {
  icon: LucideIcon
  title: string
  outcome: string
  detail: string
}[] = [
  {
    icon: ScanSearch,
    title: 'Discover',
    outcome: 'Neue Firmen nach Branche, Region und Signal — präzise, nicht zufällig.',
    detail: 'Google Places für die Firmensuche, ergänzende Website-Angaben und Import eigener Listen.',
  },
  {
    icon: Target,
    title: 'Leads',
    outcome: 'Qualifizieren, segmentieren, exportieren — die Liste, die dein Vertrieb wirklich anruft.',
    detail: 'Lead Score, Filter nach Bundesland, PLZ und Branche. Export mit allen aktiven Kriterien — auch große Volumen.',
  },
  {
    icon: Handshake,
    title: 'Close',
    outcome: 'Pipeline, Anrufe, Historie — dann die Sequenz aus derselben Datenbasis.',
    detail: 'Sales Hub mit Timeline. Outreach-Kampagnen mit Zielgruppe aus deinen Leads und geplantem Versand.',
  },
]

export const WORKFLOW_STEPS = [
  { step: '01', title: 'Ziel definieren', text: 'Branche und Region wählen — oder Direct mit deiner Domain-Liste.' },
  { step: '02', title: 'Leads schärfen', text: 'Kontakte prüfen, filtern und gruppieren. Vor E-Mail-Kampagnen die Versandberechtigung dokumentieren.' },
  { step: '03', title: 'Vertrieb führen', text: 'Stage, Anruf, Rückruf — jede Aktion hängt am Lead.' },
  { step: '04', title: 'Outreach auslösen', text: 'Absender einrichten, Versandberechtigungen prüfen und eine Kampagne sofort oder terminiert starten.' },
]

export const PERSONAS: {
  id: string
  label: string
  headline: string
  bullets: string[]
  cta: string
}[] = [
  {
    id: 'agentur',
    label: 'Agentur',
    headline: 'Ein Mandant. Ein Workspace. Leads, Pipeline und Mail — ohne Tool-Zirkus.',
    bullets: [
      'Discover & Direct für jedes Kundenprojekt',
      'Sequenzen, Kalender und Absender im gleichen System',
      'Weniger Handoffs — mehr abrechenbare Ergebnisse',
    ],
    cta: 'Als Agentur einsteigen',
  },
  {
    id: 'email',
    label: 'E-Mail Marketing',
    headline: 'Listen, die zur Zielgruppe passen — und Kampagnen, die pünktlich rausgehen.',
    bullets: [
      'Zielgruppe aus Filtern oder Auswahl — kein blindes CSV-Werfen',
      'Absender-Pool, Signatur, Rotation',
      'Geplanter Start: Montag 9:00, ohne manuelles Nachziehen',
    ],
    cta: 'Als E-Mail-Profi einsteigen',
  },
  {
    id: 'vertrieb',
    label: 'B2B-Vertrieb',
    headline: 'Vom ersten Firmenkontakt bis zum nächsten Anruf — ohne Excel-Grab.',
    bullets: [
      'Pipeline mit Stages und nachvollziehbarer Historie',
      'Anruf-Ergebnis und Rückruf direkt am Lead',
      'Impressum, Score und Kontakt auf einem Screen',
    ],
    cta: 'Als Vertrieb einsteigen',
  },
  {
    id: 'unternehmen',
    label: 'Unternehmen',
    headline: 'Ein Login für Suche, Vertrieb und Outreach — ohne eigenes Ops-Team.',
    bullets: [
      'Deutschland-first: PLZ, Bundesland, Impressum-Felder',
      'Rechtsgrundlage und Do-not-contact im Datensatz',
      'KI-Joystick: Discover und Kampagne per Anweisung',
    ],
    cta: 'Als Unternehmen einsteigen',
  },
]

export const FEATURE_BLOCKS: {
  icon: LucideIcon
  title: string
  body: string
}[] = [
  {
    icon: ScanSearch,
    title: 'Deutschland als Heimatmarkt',
    body: 'Firmen nach Branche und Region. Impressum liefert E-Mail, Telefon, Geschäftsführung und Registerdaten — strukturiert, nicht aus dem Bauch.',
  },
  {
    icon: Mail,
    title: 'Outreach ohne Bruchstellen',
    body: 'Sequenz, Zielgruppe, Performance und Antworten — dieselbe Oberfläche wie deine Pipeline. Kein Export, kein Tab-Hopping.',
  },
  {
    icon: Zap,
    title: 'KI-Joystick',
    body: '„Discover Handwerk München, Ordner anlegen, Kampagne Freitag.“ Der Agent setzt um — du prüfst und gibst frei.',
  },
  {
    icon: Users,
    title: 'Lead Intelligence',
    body: 'Google Business und Direct getrennt. Gruppen, Bulk-Auswahl, Export mit allen Filtern. Eine Wahrheit für Marketing und Vertrieb.',
  },
]

export const TRUST_ITEMS: {
  icon: LucideIcon
  title: string
  text: string
}[] = [
  {
    icon: Shield,
    title: 'Professionell statt fragwürdig',
    text: 'Rechtsgrundlage pro Lead, Opt-out-Status, dokumentierte Historie. B2B mit Anstand — technisch vorbereitet, rechtlich in deiner Hand.',
  },
  {
    icon: Building2,
    title: 'Daten, die tragen',
    text: 'Impressum-Felder, Score, Kanäle, Export. Ein Workspace statt fünf Listenversionen in geteilten Ordnern.',
  },
  {
    icon: Send,
    title: 'Versand mit Köpfchen',
    text: 'Absender-Rotation, Versandfenster, Antworten im Produkt. Versandberechtigungen und Abmeldungen werden vor dem Versand geprüft.',
  },
]

export const FAQ_ITEMS: { q: string; a: string }[] = [
  {
    q: 'Für wen ist LeadFactory gebaut?',
    a: 'Für Marketing-Agenturen, E-Mail-Verantwortliche, B2B-Vertrieb und Geschäftsführung — überall dort, wo deutsche Firmenkontakte gefunden, bewertet und kontaktiert werden müssen. In einem System, nicht in fünf Abos.',
  },
  {
    q: 'Warum gibt es keinen Gratis-Test?',
    a: 'Weil du ab Tag eins echte Kapazität bekommst: Monatskontingent plus Bonus-Discover und Bonus-Mails bei Aktivierung. Kein Spielgeld — ein Workspace, der sofort arbeitet.',
  },
  {
    q: 'Woher kommen die Leads?',
    a: 'Die Firmensuche nutzt derzeit Google Places. Ergänzend kannst du Website-Angaben erfassen und eigene Listen importieren. Im Kaufkatalog erscheinen nur gesondert zum Verkauf freigegebene Datensätze; ihre Verfügbarkeit kann von Suchergebnissen abweichen.',
  },
  {
    q: 'Wie läuft die Zahlung?',
    a: 'Konto anlegen, E-Mail bestätigen und einen Monatsplan wählen. Nach bestätigter Stripe-Zahlung wird der Workspace freigeschaltet. Das Kontingent erneuert sich zu Beginn des jeweiligen Abrechnungszeitraums. Ein Datenbankkauf wird separat einmalig bezahlt.',
  },
  {
    q: 'Ersetzt das mein CRM?',
    a: 'LeadFactory ist deine Lead- und Outreach-Fabrik vor dem CRM: Suchen, qualifizieren, anrufen, mailen. Viele Teams ersetzen damit Listen-Tool plus Mailer plus lose Sheets.',
  },
  {
    q: 'Was ist ein Discover-Lauf?',
    a: 'Ein kompletter Sammeljob: z. B. „Software München“ oder Direct-Scan über Domains — inklusive Anreicherung nach deinen Einstellungen. Zählt gegen dein Kontingent.',
  },
  {
    q: 'Kann ich auch nur eine Datenbank kaufen — ohne Abo?',
    a: 'Ja. Im Datenbank-Shop wählst du Branche, Region und Anzahl, siehst eine Live-Vorschau und bezahlst einmalig. Nach bestätigter Zahlung und Bereitstellung kannst du CSV, Excel oder JSON herunterladen. Ein Monatsabo ist dafür nicht erforderlich.',
  },
  {
    q: 'Wie schnell bin ich live?',
    a: 'Nach E-Mail-Bestätigung und bestätigter Zahlung kannst du im Workspace starten. Für E-Mail-Kampagnen richtest du zusätzlich einen Absender ein und dokumentierst die Versandberechtigung der Empfänger.',
  },
]

export const SEO_FOOTER_LINKS = {
  produkt: [
    { label: 'Datenbank-Shop', href: '/datenbanken' },
    { label: 'Wissen & Branchen', href: '/wissen/branchen' },
    { label: 'Firmenadressen', href: '/leads/firmenadressen-kaufen' },
    { label: 'Google Business Leads', href: '/leads/google-business-leads' },
    { label: 'E-Mail Marketing B2B', href: '/leads/e-mail-marketing-b2b' },
  ],
  zielgruppe: [
    { label: 'Marketing-Agenturen', href: '#zielgruppen' },
    { label: 'E-Mail-Marketing', href: '#zielgruppen' },
    { label: 'B2B-Vertrieb', href: '#zielgruppen' },
  ],
  recht: [
    { label: 'Impressum', href: '/impressum' },
    { label: 'Datenschutz', href: '/datenschutz' },
    { label: 'AGB', href: '/agb' },
  ],
}

export const HERO = {
  kicker: 'LeadFactory · Unternehmenskontakte für Deutschland',
  title: 'Dein nächster Deal beginnt',
  titleAccent: ' mit der richtigen Firma.',
  sub: 'Finde Unternehmen, organisiere deine Kontakte und steuere Vertrieb und E-Mail-Kampagnen in einem Workspace — für Freelancer, Agenturen und Teams.',
  subLine2: 'Wähle einen monatlichen Workspace-Plan oder kaufe eine verfügbare Datenbank einmalig ohne Abo.',
  ctaPrimary: 'Konto erstellen',
  ctaSecondary: 'Ablauf ansehen',
  trust: [
    'Freischaltung nach bestätigter Zahlung',
    'Bis zu 110 Discover-Läufe/Monat (Agency)',
    'Für den deutschen Markt entwickelt',
  ],
}

export const PROOF_STRIP = [
  { value: '50+18', label: 'Discover', sub: 'Growth: Monat + Bonus bei Start' },
  { value: '24k', label: 'E-Mails', sub: 'Growth: 16.000 + 8.000 Bonus' },
  { value: '1', label: 'System', sub: 'Suche → Vertrieb → Outreach' },
]

export const SECTIONS = {
  product: {
    kicker: 'Plattform',
    title: 'Eine Fabrik.',
    accent: 'Drei Kräfte.',
    lead: 'Kein weiteres Export-Tool. Kein zweites Mail-Login. Die komplette Kette — von der Firmensuche bis zur geplanten Sequenz.',
  },
  workflow: {
    kicker: 'Ablauf',
    title: 'Vier Schritte. Ein Umsatzfluss.',
    cta: 'Workspace freischalten',
  },
  personas: {
    kicker: 'Zielgruppen',
    title: 'Gebaut für Teams, die Umsatz liefern — nicht nur Listen.',
  },
  features: {
    kicker: 'Leistung',
    title: 'Alles für die Arbeit mit deinen Unternehmenskontakten.',
  },
  trust: {
    kicker: 'Sicherheit',
    title: 'Seriös im deutschen B2B. Ohne Kompromiss bei der Kontrolle.',
  },
  final: {
    title: 'Der Markt wartet nicht.',
    titleLine2: 'Deine Pipeline auch nicht.',
    sub: 'Erstelle dein Konto und wähle den passenden Monatsplan. Oder stelle im Datenkatalog eine Liste für den einmaligen Kauf zusammen.',
    cta: 'Konto erstellen',
  },
  footer: {
    tagline: 'Die B2B Revenue Engine für Deutschland — Discover, Vertrieb, Outreach in einem Workspace.',
  },
}
