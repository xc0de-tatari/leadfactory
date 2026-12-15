/** imgbox.com — Bild-Hosting für E-Mail-Kampagnen (https://imgbox.com). */

/** URL muss mit https:// beginnen und mit .png oder .img enden */
export function isValidImgboxImageUrl(url: string): boolean {
  const u = url.trim()
  if (!/^https:\/\//i.test(u)) return false
  if (/\.(png|img)(\?.*)?$/i.test(u)) return true
  if (/imgbox\.com/i.test(u) && /\.(png|jpe?g|gif|webp)(\?.*)?$/i.test(u)) return true
  return false
}

/** imgbox-URLs ohne Dateiendung → .png anhängen (Woodpecker-/Guide-Hinweis). */
export function normalizeImgboxImageUrl(url: string): string {
  const u = url.trim().replace(/["']/g, '')
  if (!u || isValidImgboxImageUrl(u)) return u
  if (!/^https:\/\/[^/]*imgbox\.com\//i.test(u)) return u
  if (/\.(png|img|jpe?g|gif|webp)(\?.*)?$/i.test(u)) return u
  const base = u.replace(/\/+$/, '').split('?')[0]
  const candidate = `${base}.png`
  return isValidImgboxImageUrl(candidate) ? candidate : u
}

/** HTML-Snippet von imgbox („HTML-Code“) — src-URL muss mit .png (oder .img) enden. */
export function parseImgboxImageUrl(input: string): string | null {
  const raw = input.trim()
  if (!raw) return null

  const tryUrl = (candidate: string): string | null => {
    const normalized = normalizeImgboxImageUrl(candidate)
    return isValidImgboxImageUrl(normalized) ? normalized : null
  }

  const direct = tryUrl(raw)
  if (direct) return direct

  const srcMatch = raw.match(/src=["'](https?:\/\/[^"']+)["']/i)
  if (srcMatch) {
    const fromSrc = tryUrl(srcMatch[1])
    if (fromSrc) return fromSrc
  }

  const urlMatch = raw.match(/(https?:\/\/[^\s"'<>]+\.(?:png|img))/i)
  if (urlMatch) {
    const fromExt = tryUrl(urlMatch[1])
    if (fromExt) return fromExt
  }

  const anyHttps = raw.match(/(https?:\/\/[^\s"'<>]+imgbox[^\s"'<>]*)/i)
  if (anyHttps) {
    const fromHost = tryUrl(anyHttps[1])
    if (fromHost) return fromHost
  }

  return null
}

export function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

export const IMGBOX_UPLOAD_URL = 'https://imgbox.com/'
