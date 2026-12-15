/**
 * Vorschau im Browser — kein Server-Upload beim Datei-Drop (große Excel-Listen).
 */
import * as XLSX from 'xlsx'
import type {
  LeadImportMappedRow,
  LeadImportPreview,
  LeadImportTargetField,
} from './leadImport'

const MAX_IMPORT_ROWS = 50_000
const MAX_IMPORT_FILE_BYTES = 50 * 1024 * 1024
const SAMPLE_ROWS = 5

const IMPORT_TARGETS: LeadImportTargetField[] = [
  'company_name',
  'contact_name',
  'phone',
  'email',
  'street',
  'city',
  'postal_code',
]

const TARGET_ALIASES: Record<LeadImportTargetField, string[]> = {
  company_name: [
    'company', 'company_name', 'unternehmen', 'firma', 'firmenname', 'organization',
    'organisation', 'business', 'kunde', 'account', 'name',
  ],
  contact_name: [
    'contact', 'contact_name', 'ansprechpartner', 'kontakt', 'kontaktperson', 'person',
    'fullname', 'full_name', 'vorname_nachname',
  ],
  phone: ['phone', 'telefon', 'tel', 'mobile', 'handy', 'telefonnummer', 'phone_number'],
  email: ['email', 'e_mail', 'e-mail', 'mail', 'email_address', 'e_mail_adresse'],
  street: ['street', 'straße', 'strasse', 'address', 'adresse', 'street_address', 'anschrift'],
  city: ['city', 'stadt', 'ort', 'location', 'standort', 'gemeinde'],
  postal_code: ['postal_code', 'plz', 'zip', 'zipcode', 'postcode', 'postleitzahl'],
}

function normHeader(name: string): string {
  let s = name.trim().toLowerCase()
  s = s.replace(/ä/g, 'a').replace(/ö/g, 'o').replace(/ü/g, 'u').replace(/ß/g, 'ss')
  s = s.replace(/[^\w]+/g, '_').replace(/^_|_$/g, '')
  return s
}

function cellStr(val: unknown): string | null {
  if (val == null || val === '') return null
  const s = String(val).trim()
  if (!s || s.toLowerCase() === 'nan') return null
  if (s.endsWith('.0') && /^\d+\.0$/.test(s)) return s.slice(0, -2)
  return s
}

export function suggestColumnMapping(columns: string[]): Record<string, string | null> {
  const used = new Set<string>()
  const result: Record<string, string | null> = Object.fromEntries(
    IMPORT_TARGETS.map(t => [t, null]),
  )
  const normToCol: Record<string, string> = {}
  for (const col of columns) normToCol[normHeader(col)] = col

  for (const target of IMPORT_TARGETS) {
    const aliases = TARGET_ALIASES[target]
    for (const alias of aliases) {
      if (alias in normToCol) {
        const col = normToCol[alias]
        if (!used.has(col)) {
          result[target] = col
          used.add(col)
        }
        break
      }
    }
    if (result[target]) continue
    for (const [norm, col] of Object.entries(normToCol)) {
      if (used.has(col)) continue
      if (aliases.some(a => norm.includes(a) || a.includes(norm))) {
        result[target] = col
        used.add(col)
        break
      }
    }
  }

  if (!result.company_name) {
    for (const key of ['name', 'firma', 'unternehmen']) {
      if (key in normToCol && !used.has(normToCol[key])) {
        result.company_name = normToCol[key]
        used.add(normToCol[key])
        break
      }
    }
  }

  const first = normToCol.first_name || normToCol.vorname
  const last = normToCol.last_name || normToCol.nachname
  if (first && last && !result.contact_name) {
    result.contact_name = `${first}|${last}`
  }

  return result
}

type RowMatrix = string[][]

function decodeCsvText(raw: ArrayBuffer): string {
  const bytes = new Uint8Array(raw)
  for (const encoding of ['utf-8', 'iso-8859-1'] as const) {
    try {
      const text = new TextDecoder(encoding).decode(bytes)
      if (text) return text
    } catch {
      /* next */
    }
  }
  return new TextDecoder().decode(bytes)
}

function parseCsvMatrix(text: string): RowMatrix {
  const sep = text.split('\n').slice(0, 20).join('\n').includes(';') ? ';' : ','
  const lines = text.split(/\r?\n/).filter(l => l.trim())
  if (!lines.length) return []
  return lines.map(line => {
    const out: string[] = []
    let cur = ''
    let inQ = false
    for (let i = 0; i < line.length; i++) {
      const ch = line[i]
      if (ch === '"') {
        inQ = !inQ
        continue
      }
      if (!inQ && ch === sep) {
        out.push(cur.trim())
        cur = ''
        continue
      }
      cur += ch
    }
    out.push(cur.trim())
    return out
  })
}

function matrixToPreview(filename: string, rows: RowMatrix): LeadImportPreview {
  if (!rows.length) throw new Error('Die Datei enthält keine Datenzeilen.')
  const headers = rows[0].map(h => String(h).trim())
  const dataRows = rows.slice(1).filter(r => r.some(c => cellStr(c)))
  if (dataRows.length > MAX_IMPORT_ROWS) {
    throw new Error(
      `Maximal ${MAX_IMPORT_ROWS.toLocaleString('de-DE')} Zeilen pro Import — Datei hat ${dataRows.length.toLocaleString('de-DE')}.`,
    )
  }
  const sample_rows = dataRows.slice(0, SAMPLE_ROWS).map(row => {
    const obj: Record<string, string | null> = {}
    headers.forEach((h, i) => {
      obj[h] = cellStr(row[i])
    })
    return obj
  })
  return {
    filename: filename || 'import.csv',
    row_count: dataRows.length,
    columns: headers,
    sample_rows,
    suggested_mapping: suggestColumnMapping(headers),
    parsed_matrix: [headers, ...dataRows],
  }
}

export function extractMappedImportRows(
  matrix: string[][],
  mapping: Record<string, string>,
): LeadImportMappedRow[] {
  if (!matrix.length) return []
  const headers = matrix[0]
  const colIndex: Record<string, number> = {}
  headers.forEach((h, i) => {
    colIndex[h] = i
  })

  const dataRows = matrix.slice(1).filter(r => r.some(c => cellStr(c)))
  return dataRows.map(row => {
    const out = {} as LeadImportMappedRow
    for (const field of IMPORT_TARGETS) {
      const col = mapping[field]
      if (!col) {
        out[field] = null
        continue
      }
      if (col.includes('|')) {
        const parts = col.split('|').map(p => p.trim()).filter(Boolean)
        const vals = parts
          .map(p => (p in colIndex ? cellStr(row[colIndex[p]]) : null))
          .filter((v): v is string => Boolean(v))
        out[field] = vals.length ? vals.join(' ') : null
      } else if (col in colIndex) {
        out[field] = cellStr(row[colIndex[col]])
      } else {
        out[field] = null
      }
    }
    return out
  })
}

/** Excel → CSV vor dem Server-Upload (deutlich kleiner, stabiler bei großen Listen). */
export async function leadImportUploadFile(file: File): Promise<File> {
  const lower = file.name.toLowerCase()
  if (lower.endsWith('.csv')) return file

  const raw = await file.arrayBuffer()
  const wb = XLSX.read(raw, { type: 'array', raw: false })
  const sheet = wb.Sheets[wb.SheetNames[0]]
  if (!sheet) throw new Error('Die Excel-Datei enthält kein Tabellenblatt.')
  const csv = XLSX.utils.sheet_to_csv(sheet, { FS: ';' })
  const base = file.name.replace(/\.[^.]+$/, '') || 'import'
  return new File([csv], `${base}.csv`, { type: 'text/csv' })
}

export async function parseLeadImportFile(file: File): Promise<LeadImportPreview> {
  if (file.size > MAX_IMPORT_FILE_BYTES) {
    throw new Error(`Datei ist zu groß (max. ${MAX_IMPORT_FILE_BYTES / (1024 * 1024)} MB).`)
  }
  const lower = file.name.toLowerCase()
  const raw = await file.arrayBuffer()

  if (lower.endsWith('.xlsx') || lower.endsWith('.xls')) {
    const wb = XLSX.read(raw, { type: 'array', raw: false })
    const sheet = wb.Sheets[wb.SheetNames[0]]
    if (!sheet) throw new Error('Die Excel-Datei enthält kein Tabellenblatt.')
    const rows = XLSX.utils.sheet_to_json<(string | number | null)[]>(sheet, {
      header: 1,
      defval: '',
      raw: false,
    }) as (string | number | null)[][]
    const matrix: RowMatrix = rows.map(r =>
      (Array.isArray(r) ? r : []).map(c => (c == null ? '' : String(c))),
    )
    return matrixToPreview(file.name, matrix)
  }

  const text = decodeCsvText(raw)
  return matrixToPreview(file.name, parseCsvMatrix(text))
}
