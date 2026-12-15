/** Plain-Text-Bearbeitung ↔ einfaches HTML für Kampagnen-Blöcke (Anrede, Inhalt, Signatur-Text). */

const BLOCK_END = /<\/(p|div|h[1-6]|li|tr)>/gi
const HTML_SOURCE_RE = /<(?:p|br|div|strong|em|b|i|span|a)\b/i
const ESCAPED_HTML_RE = /&lt;(?:\/)?(?:p|br|div|strong|em|b|span|a)\b/i

function decodeHtmlEntities(s: string): string {
  return s
    .replace(/&nbsp;/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
}

function unwrapNestedParagraphs(html: string): string {
  let s = html.trim()
  let prev = ''
  while (prev !== s) {
    prev = s
    s = s.replace(/<p[^>]*>\s*(<p[^>]*>)/gi, '$1')
    s = s.replace(/(<\/p>)\s*<\/p>/gi, '$1')
  }
  return s
}

/** Repariert z. B. nach Undo: &lt;p&gt;…&lt;/p&gt; oder doppelt verschachtelte <p>. */
export function repairComposeHtml(html: string): string {
  let s = (html || '').trim()
  if (!s) return ''

  for (let i = 0; i < 4 && ESCAPED_HTML_RE.test(s); i++) {
    s = decodeHtmlEntities(s)
  }

  return unwrapNestedParagraphs(s)
}

function isHtmlSource(text: string): boolean {
  return HTML_SOURCE_RE.test(text) || ESCAPED_HTML_RE.test(text)
}

export function htmlToComposeText(html: string): string {
  let s = repairComposeHtml(html)
  if (!s) return ''

  if (!/<[a-z][\s>]/i.test(s)) return s

  s = s.replace(/<br\s*\/?>/gi, '\n')
  s = s.replace(BLOCK_END, '\n')
  s = s.replace(/<p[^>]*>/gi, '')
  s = s.replace(/<div[^>]*>/gi, '')
  s = s.replace(/<[^>]+>/g, '')
  s = decodeHtmlEntities(s)

  return s
    .split('\n')
    .map(line => line.replace(/\s+$/g, ''))
    .join('\n')
    .replace(/\n{3,}/g, '\n\n')
    .replace(/\n+$/, '')
}

function escapeHtmlLine(line: string): string {
  return line
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
}

export function composeTextToHtml(text: string): string {
  const raw = text.replace(/\r\n/g, '\n')
  if (!raw.trim()) return ''

  if (isHtmlSource(raw)) {
    return repairComposeHtml(raw.trim())
  }

  const parts = raw.split(/\n{2,}/)
  const paragraphs: string[] = []

  for (const part of parts) {
    const lines = part.split('\n')
    if (lines.length === 1) {
      const line = lines[0]
      if (line.trim() === '') paragraphs.push('<p><br></p>')
      else paragraphs.push(`<p>${escapeHtmlLine(line)}</p>`)
      continue
    }
    const inner = lines
      .map((line, i) => {
        if (line.trim() === '' && i < lines.length - 1) return '<br>'
        if (line.trim() === '') return ''
        return escapeHtmlLine(line)
      })
      .filter((x, i, arr) => x !== '' || (x === '' && i > 0 && arr[i - 1] !== '<br>'))
    paragraphs.push(`<p>${inner.join('<br>')}</p>`)
  }

  return paragraphs.join('\n')
}
