/** Onboarding Tour — einmalig oder jederzeit wiederholbar. */

export const ONBOARDING_VERSION = 'v2'
const STORAGE_PREFIX = `lf-onboarding-complete-${ONBOARDING_VERSION}`

function storageKey(userId?: string | null): string {
  return userId ? `${STORAGE_PREFIX}-${userId}` : STORAGE_PREFIX
}

export type OnboardingStep = {
  id: string
  kicker: string
  title: string
  accent: string
  body: string
  bullets: string[]
  tab?: import('./homeAgent').AppTab
  taskId?: string
  icon: 'sparkles' | 'home' | 'joystick' | 'discover' | 'leads' | 'sales' | 'outreach' | 'ready'
}

export const ONBOARDING_STEPS: OnboardingStep[] = [
  {
    id: 'welcome',
    kicker: 'LeadFactory',
    title: 'Dein',
    accent: 'Control Center',
    body: 'Finde Unternehmen, organisiere Kontakte und bereite deinen Vertrieb vor. Die Tour zeigt dir die wichtigsten Schritte.',
    bullets: [
      'Home als Morgen-Check-in mit Live-KPIs',
      'KI-Joystick: Playbooks statt Chat-Roulette',
      'Eigener Workspace — sicher und mandantenfähig',
    ],
    icon: 'sparkles',
  },
  {
    id: 'home',
    kicker: 'Home',
    title: 'Prioritäten',
    accent: 'auf einen Blick',
    body: 'Uhr, Wetter und Kennzahlen zeigen sofort, wo du heute Hebel ansetzt.',
    bullets: [
      'Gewartet → Antworten im Sales Hub',
      'Agenda: geplante Kampagnen & Discover-Jobs',
      'Schnellzugriffe in die richtigen Bereiche',
    ],
    tab: 'home',
    icon: 'home',
  },
  {
    id: 'joystick',
    kicker: 'KI-Joystick',
    title: 'Geführt',
    accent: 'zum Ergebnis',
    body: 'Fünf Playbooks führen dich durch Outreach, Discovery, Leads, Sales und Pulse — mit Kalender, wenn du planen willst.',
    bullets: [
      'Outreach: Sequenzen, Snippets, Logo, optional Auto-Start',
      'CSV/Excel-Import mit KI-Review',
      'Discovery wie im Collect-Wizard — sofort oder geplant',
    ],
    taskId: 'campaign_setup',
    icon: 'joystick',
  },
  {
    id: 'discover',
    kicker: 'Discover',
    title: 'Leads',
    accent: 'finden',
    body: 'Google Places plus Impressum-Anreicherung in einem Lauf. Pulse zeigt Fortschritt in Echtzeit.',
    bullets: [
      'Branche, Region, Tiefe im Discover-Tab',
      'Jobs bei Abbruch neu starten',
      'Geplante Läufe starten automatisch',
    ],
    tab: 'collect',
    icon: 'discover',
  },
  {
    id: 'leads',
    kicker: 'Leads',
    title: 'Struktur',
    accent: '& Export',
    body: 'Filtern, gruppieren, exportieren — der Joystick legt Stadt-Ordner in Sekunden an.',
    bullets: [
      'Suche mit Filtern und Lead-Gruppen',
      'Bulk-Export als CSV/Excel',
      'Kanäle: Google Business & Direct',
    ],
    tab: 'leads',
    icon: 'leads',
  },
  {
    id: 'sales',
    kicker: 'Sales Hub',
    title: 'Pipeline',
    accent: 'die antwortet',
    body: 'Gewartet in Türkis, Termine im Kalender, Aufgaben mit Fälligkeit — alles in einer Sales-Oberfläche.',
    bullets: [
      'Kampagnen-Antworten landen in Gewartet',
      'Pipeline per Drag & Drop',
      'Tages-Snapshot über den Joystick',
    ],
    tab: 'sales',
    icon: 'sales',
  },
  {
    id: 'outreach',
    kicker: 'Outreach',
    title: 'Kampagnen',
    accent: 'die skalieren',
    body: 'Editor, Marketing-Kalender, Signaturen und Domain-Setup — mehrere Absender-Accounts möglich.',
    bullets: [
      'Domain verifizieren, DNS bei deinem Provider',
      'Versandberechtigung dokumentieren, dann starten oder Termin wählen',
      'KI verfeinert E-Mail-Texte (mit OpenAI-Key)',
    ],
    tab: 'campaigns',
    icon: 'outreach',
  },
  {
    id: 'ready',
    kicker: 'Los geht’s',
    title: 'Starte mit dem',
    accent: 'Joystick',
    body: 'Beginne mit einer Firmensuche oder importiere deine eigene Liste. Prüfe die Kontakte, bevor du eine Kampagne vorbereitest.',
    bullets: [
      '„Loslegen“ öffnet die Firmensuche',
      'Tour jederzeit über „Tour“ auf Home',
      'Profil: Workspace, Team, Domains & Signatur',
    ],
    tab: 'collect',
    icon: 'ready',
  },
]

export function isOnboardingComplete(userId?: string | null): boolean {
  try {
    return localStorage.getItem(storageKey(userId)) === '1'
  } catch {
    return false
  }
}

export function setOnboardingComplete(userId?: string | null): void {
  try {
    localStorage.setItem(storageKey(userId), '1')
  } catch {
    /* ignore */
  }
}

export function resetOnboarding(userId?: string | null): void {
  try {
    localStorage.removeItem(storageKey(userId))
  } catch {
    /* ignore */
  }
}
