export const BODY_MARKERS = {
  inhalt: '<!-- inhalt -->',
  signatur: '<!-- signatur -->',
} as const

export const DEFAULT_ANREDE_HTML = '<p>{{anrede_komma}}</p>'

export const DEFAULT_INHALT_HTML = `<p>Ich melde mich kurz bei Ihnen — hier Ihr Angebot / Ihre Idee in 2–3 Sätzen.</p>`

export const DEFAULT_SIGNATUR_HTML = `<p>Mit freundlichen Grüßen</p>
<p><strong>Ihr Name</strong><br/>Ihre Firma · {{stadt}}</p>`

export const DEFAULT_STEP_BODY = [
  DEFAULT_ANREDE_HTML,
  BODY_MARKERS.inhalt,
  DEFAULT_INHALT_HTML,
  BODY_MARKERS.signatur,
  DEFAULT_SIGNATUR_HTML,
].join('\n')

export type EmailBodySections = {
  anrede: string
  inhalt: string
  signatur: string
}

import { expandSignatureHtml, normalizeSignatureStorage } from './campaignSignature'

export function splitBodyHtml(html: string): EmailBodySections {
  const raw = (html || '').trim()
  if (!raw) {
    return {
      anrede: DEFAULT_ANREDE_HTML,
      inhalt: DEFAULT_INHALT_HTML,
      signatur: DEFAULT_SIGNATUR_HTML,
    }
  }

  const inhaltIdx = raw.search(/<!--\s*inhalt\s*-->/i)
  const signaturIdx = raw.search(/<!--\s*signatur\s*-->/i)

  if (inhaltIdx >= 0 && signaturIdx >= 0 && signaturIdx > inhaltIdx) {
    const anrede = raw.slice(0, inhaltIdx).trim()
    const inhalt = raw
      .slice(inhaltIdx, signaturIdx)
      .replace(/<!--\s*inhalt\s*-->/i, '')
      .trim()
    const signatur = normalizeSignatureStorage(
      raw.slice(signaturIdx).replace(/<!--\s*signatur\s*-->/i, '').trim(),
    )
    return { anrede, inhalt, signatur }
  }

  if (signaturIdx >= 0) {
    const anredeInhalt = raw.slice(0, signaturIdx).trim()
    const signatur = normalizeSignatureStorage(
      raw.slice(signaturIdx).replace(/<!--\s*signatur\s*-->/i, '').trim(),
    )
    return {
      anrede: '',
      inhalt: anredeInhalt,
      signatur,
    }
  }

  return {
    anrede: '',
    inhalt: raw,
    signatur: '',
  }
}

export function mergeBodyHtml(sections: EmailBodySections): string {
  return [
    sections.anrede.trim(),
    BODY_MARKERS.inhalt,
    sections.inhalt.trim(),
    BODY_MARKERS.signatur,
    expandSignatureHtml(sections.signatur.trim()),
  ].join('\n')
}

export { ALL_COMPOSER_PLACEHOLDERS as MERGE_VARIABLES } from './composerPlaceholders'

export function insertVariable(text: string, key: string, cursor: number): string {
  const token = `{{${key}}}`
  return text.slice(0, cursor) + token + text.slice(cursor)
}
