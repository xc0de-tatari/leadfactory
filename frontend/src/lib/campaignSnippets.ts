/** Hochwertige E-Mail-Snippets für die Composer-Toolbar. */

export type CampaignSnippet = {
  id: string
  label: string
  description: string
  html: string
  section: 'anrede' | 'inhalt' | 'signatur'
}

export const CAMPAIGN_SNIPPETS: CampaignSnippet[] = [
  {
    id: 'anrede-standard',
    label: 'Standard-Anrede',
    description: 'Platzhalter {{anrede_komma}} — wird pro Lead ersetzt',
    section: 'anrede',
    html: '<p>{{anrede_komma}}</p>',
  },
  {
    id: 'anrede-personal',
    label: 'Persönlicher Einstieg',
    description: 'Anrede + kurzer Bezug zur Firma',
    section: 'anrede',
    html: '<p>{{anrede_komma}}</p>\n<p>bezogen auf <strong>{{firma}}</strong> in {{stadt}} —</p>',
  },
  {
    id: 'hook-value',
    label: 'Nutzen-Hook',
    description: 'Kurzer Einstieg mit konkretem Mehrwert',
    section: 'inhalt',
    html: `<p>Wir unterstützen Unternehmen wie <strong>{{firma}}</strong> dabei, qualifizierte B2B-Kontakte schneller zu identifizieren — ohne Streuverluste.</p>`,
  },
  {
    id: 'soft-cta',
    label: 'Soft CTA',
    description: 'Einladung ohne Druck',
    section: 'inhalt',
    html: `<p>Hätten Sie in den nächsten Tagen <strong>15 Minuten</strong> für einen kurzen Austausch? Ich richte mich gern nach Ihrem Kalender.</p>`,
  },
  {
    id: 'follow-up',
    label: 'Follow-up',
    description: 'Freundliche Erinnerung',
    section: 'inhalt',
    html: `<p>Ich melde mich einmalig nach — falls das Thema für Sie gerade nicht passt, geben Sie mir gern kurz Bescheid.</p>`,
  },
  {
    id: 'social-proof',
    label: 'Vertrauen',
    description: 'Subtiler Social Proof',
    section: 'inhalt',
    html: `<p>Ähnliche Teams im Mittelstand setzen uns ein, um Outreach und Pipeline in <strong>einem System</strong> zu bündeln.</p>`,
  },
  {
    id: 'signature-divider',
    label: 'Signatur-Trenner',
    description: 'Feine Linie vor der Signatur',
    section: 'signatur',
    html: `<p style="margin-top:20px;border-top:1px solid #e2e8f0;padding-top:14px;font-size:13px;color:#64748b;">Mit freundlichen Grüßen</p>`,
  },
  {
    id: 'signature-contact',
    label: 'Kontaktblock',
    description: 'Name, Rolle, Firma',
    section: 'signatur',
    html: `<p style="margin:0;font-size:14px;line-height:1.5;"><strong>Ihr Name</strong><br/><span style="color:#64748b;">Position · Ihre Firma</span><br/><a href="mailto:" style="color:#0d9488;text-decoration:none;">E-Mail</a> · <span style="color:#64748b;">Telefon</span></p>`,
  },
]

/** Kurze Betreff-Vorlagen (Plaintext, mit Platzhaltern). */
export type SubjectSnippet = {
  id: string
  label: string
  text: string
}

export const SUBJECT_SNIPPETS: SubjectSnippet[] = [
  {
    id: 'subject-offer',
    label: 'Angebot',
    text: 'Kurzes Angebot für {{firma}}',
  },
  {
    id: 'subject-intro',
    label: 'Kennenlernen',
    text: '{{firma}} — kurzer Austausch?',
  },
  {
    id: 'subject-follow',
    label: 'Nachfassen',
    text: 'Noch einmal zu unserem Thema — {{firma}}',
  },
  {
    id: 'subject-idea',
    label: 'Idee',
    text: 'Eine Idee für {{firma}} in {{stadt}}',
  },
]
