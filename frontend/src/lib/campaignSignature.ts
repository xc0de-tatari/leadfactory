/** Signatur mit optionalem imgbox-Bild links (nur Signatur, keine Inline-Bilder im Body). */

import { parseImgboxImageUrl } from './imgbox'
import { repairComposeHtml } from './emailComposerText'
import { mergeBodyHtml, splitBodyHtml } from './emailTemplates'

const STORE_KEY = 'leadfactory_signature_image'

const SIG_META_RE = /<!--\s*lf-sig-image:([\s\S]*?)\s*-->/i
const SIG_TEXT_MARK = '<!-- lf-sig-text -->'

export type SignatureImageMeta = {
  url: string
  sizePx: number
}

export type ParsedSignature = {
  image: SignatureImageMeta | null
  textHtml: string
}

export const SIG_SIZE_MIN = 48
export const SIG_SIZE_MAX = 112
export const SIG_SIZE_DEFAULT = 72

export function loadSignatureImagePrefs(): SignatureImageMeta | null {
  try {
    const raw = localStorage.getItem(STORE_KEY)
    if (!raw) return null
    const p = JSON.parse(raw) as SignatureImageMeta
    if (p?.url && p.sizePx) return p
  } catch {
    /* ignore */
  }
  return null
}

export function saveSignatureImagePrefs(meta: SignatureImageMeta | null) {
  if (!meta) {
    localStorage.removeItem(STORE_KEY)
    return
  }
  localStorage.setItem(STORE_KEY, JSON.stringify(meta))
}

function extractTextFromSignatureTable(html: string): string | null {
  const m = html.match(
    /<table[^>]*>[\s\S]*?<\/td>\s*<td[^>]*>([\s\S]*?)<\/td>\s*<\/tr>/i,
  )
  return m ? m[1].trim() : null
}

export function parseSignatureHtml(html: string): ParsedSignature {
  const raw = (html || '').trim()
  const metaMatch = raw.match(SIG_META_RE)
  let image: SignatureImageMeta | null = null
  let work = raw

  if (metaMatch) {
    try {
      const parsed = JSON.parse(metaMatch[1].trim()) as SignatureImageMeta
      if (parsed?.url) {
        image = {
          url: parsed.url,
          sizePx: clampSize(parsed.sizePx || SIG_SIZE_DEFAULT),
        }
      }
    } catch {
      /* ignore */
    }
    work = raw.replace(SIG_META_RE, '').trim()
  }

  const textIdx = work.indexOf(SIG_TEXT_MARK)
  if (textIdx >= 0) {
    const textHtml = repairComposeHtml(work.slice(textIdx + SIG_TEXT_MARK.length).trim())
    return { image, textHtml }
  }

  const tableText = extractTextFromSignatureTable(work)
  if (tableText != null) {
    if (!image) {
      const imgSrc = work.match(/<img[^>]+src=["']([^"']+)["']/i)
      if (imgSrc && parseImgboxImageUrl(imgSrc[1])) {
        const w = work.match(/width=["'](\d+)["']/i)
        image = {
          url: imgSrc[1],
          sizePx: clampSize(w ? Number(w[1]) : SIG_SIZE_DEFAULT),
        }
      }
    }
    return { image, textHtml: repairComposeHtml(tableText) }
  }

  if (!image) {
    const imgSrc = work.match(/<img[^>]+src=["']([^"']+)["']/i)
    if (imgSrc && parseImgboxImageUrl(imgSrc[1])) {
      const w = work.match(/width=["'](\d+)["']/i)
      image = {
        url: imgSrc[1],
        sizePx: clampSize(w ? Number(w[1]) : SIG_SIZE_DEFAULT),
      }
      work = work
        .replace(/<table[^>]*>[\s\S]*?<\/table>/gi, '')
        .replace(/<p[^>]*>\s*<img[^>]*>[\s\S]*?<\/p>/gi, '')
        .trim()
    }
  } else {
    work = work.replace(/<table[^>]*>[\s\S]*?<\/table>/gi, '').trim()
  }

  return { image, textHtml: repairComposeHtml(work.trim()) }
}

export function clampSize(px: number): number {
  return Math.min(SIG_SIZE_MAX, Math.max(SIG_SIZE_MIN, Math.round(px)))
}

/** Gespeichertes Format (editierbar, ohne Layout-Tabelle). */
export function buildSignatureStorage(image: SignatureImageMeta | null, textHtml: string): string {
  const text = (textHtml || '').trim()
  if (!image?.url) return text
  const meta = JSON.stringify({
    url: image.url,
    sizePx: clampSize(image.sizePx),
  })
  return [`<!-- lf-sig-image:${meta} -->`, SIG_TEXT_MARK, text].join('\n')
}

/** E-Mail-Vorschau / Versand: Logo links, Text rechts. */
export function expandSignatureHtml(html: string): string {
  const { image, textHtml } = parseSignatureHtml(html)
  if (!image?.url) return textHtml
  const size = clampSize(image.sizePx)
  const safe = image.url.replace(/"/g, '&quot;')
  const text = textHtml.trim() || '<p><br></p>'
  return [
    '<table cellpadding="0" cellspacing="0" border="0" role="presentation" style="margin:0;padding:0;border-collapse:collapse;">',
    '<tr>',
    `<td style="vertical-align:top;padding-right:16px;width:${size}px;">`,
    `<img src="${safe}" alt="" width="${size}" style="display:block;width:${size}px;max-width:${size}px;height:auto;max-height:${size}px;object-fit:contain;border:0;" />`,
    '</td>',
    '<td style="vertical-align:top;font-family:Arial,Helvetica,sans-serif;font-size:14px;line-height:1.5;color:#334155;">',
    text,
    '</td>',
    '</tr>',
    '</table>',
  ].join('\n')
}

/** @deprecated Alias — nutze buildSignatureStorage / expandSignatureHtml */
export function buildSignatureLayout(image: SignatureImageMeta | null, textHtml: string): string {
  return buildSignatureStorage(image, textHtml)
}

export function applySignatureImage(url: string, textHtml: string, sizePx = SIG_SIZE_DEFAULT): string {
  return buildSignatureStorage({ url, sizePx: clampSize(sizePx) }, textHtml)
}

export function updateSignatureImageSize(signaturHtml: string, sizePx: number): string {
  const p = parseSignatureHtml(signaturHtml)
  if (!p.image) return signaturHtml
  return buildSignatureStorage({ ...p.image, sizePx: clampSize(sizePx) }, p.textHtml)
}

/** Alte Kampagnen mit Tabellen-HTML in der DB → kompaktes Speicherformat. */
export function normalizeSignatureStorage(html: string): string {
  const p = parseSignatureHtml(html)
  return buildSignatureStorage(p.image, p.textHtml)
}

export function removeSignatureImage(signaturHtml: string): string {
  const p = parseSignatureHtml(signaturHtml)
  saveSignatureImagePrefs(null)
  return p.textHtml
}

export const SIGNATURE_OFF_MARKER = '<!-- no-signatur -->'

export function isSignatureEnabled(bodyHtml: string): boolean {
  return !bodyHtml.includes(SIGNATURE_OFF_MARKER)
}

export function insertHtmlBlock(current: string, block: string): string {
  const t = (current || '').trim()
  if (!t) return block
  return `${t}\n${block}`
}

/** Gespeicherte Absender-Signatur in Kampagnen-Schritt übernehmen. */
export function applySenderSignatureToBody(bodyHtml: string, senderSignatureHtml: string): string {
  const sections = splitBodyHtml(bodyHtml)
  const sig = normalizeSignatureStorage((senderSignatureHtml || '').trim())
  return mergeBodyHtml({ ...sections, signatur: sig || sections.signatur })
}

export function setSignatureEnabled(bodyHtml: string, enabled: boolean): string {
  const without = bodyHtml.replace(SIGNATURE_OFF_MARKER, '').trim()
  if (enabled) return without
  if (without.includes(SIGNATURE_OFF_MARKER)) return without
  return `${SIGNATURE_OFF_MARKER}\n${without}`
}
