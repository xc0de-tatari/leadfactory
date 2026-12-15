import { useState } from 'react'
import {
  Briefcase, Check, ExternalLink, Globe, Loader2, Mail, MapPin, Pencil, Phone, X,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { api, Lead } from '../lib/api'

export type LeadMetaSource = {
  email?: string | null
  contact_email?: string | null
  website?: string | null
  phone?: string | null
  city?: string | null
  postal_code?: string | null
  bundesland?: string | null
  industry?: string | null
}

type RowId = 'website' | 'email' | 'contact_email' | 'phone' | 'location' | 'industry'

type RowDef = {
  id: RowId
  label: string
  icon: LucideIcon
  getValue: (lead: LeadMetaSource) => string | undefined
  getEditValue?: (lead: LeadMetaSource) => string | undefined
  patchKey: keyof Lead | null
  href?: (value: string) => string | undefined
  display?: (value: string) => string
  placeholder: string
  inputType?: string
  showWhenEmpty?: boolean
}

function firmEmail(lead: LeadMetaSource): string | undefined {
  return lead.email?.trim() || undefined
}

function websiteHref(url: string): string {
  const u = url.trim()
  return u.startsWith('http://') || u.startsWith('https://') ? u : `https://${u}`
}

function websiteLabel(url: string): string {
  return url.trim().replace(/^https?:\/\//i, '').replace(/\/$/, '')
}

function locationLine(lead: LeadMetaSource): string | undefined {
  const parts = [lead.postal_code, lead.city, lead.bundesland].filter(Boolean) as string[]
  return parts.length ? parts.join(' · ') : lead.city?.trim() || undefined
}

const CORE_ROWS: RowDef[] = [
  {
    id: 'website',
    label: 'Website',
    icon: Globe,
    getValue: l => l.website?.trim() || undefined,
    patchKey: 'website',
    href: websiteHref,
    display: websiteLabel,
    placeholder: 'https://beispiel.de',
  },
  {
    id: 'email',
    label: 'E-Mail',
    icon: Mail,
    getValue: firmEmail,
    patchKey: 'email',
    href: v => `mailto:${v}`,
    placeholder: 'kontakt@firma.de',
    inputType: 'email',
  },
  {
    id: 'contact_email',
    label: 'Kontakt',
    icon: Mail,
    getValue: l => {
      const ce = l.contact_email?.trim()
      const fe = firmEmail(l)
      if (!ce || ce === fe) return undefined
      return ce
    },
    getEditValue: l => l.contact_email?.trim() || undefined,
    patchKey: 'contact_email',
    href: v => `mailto:${v}`,
    placeholder: 'person@firma.de',
    inputType: 'email',
    showWhenEmpty: true,
  },
]

const EXTRA_ROWS: RowDef[] = [
  {
    id: 'phone',
    label: 'Telefon',
    icon: Phone,
    getValue: l => l.phone?.trim() || undefined,
    patchKey: 'phone',
    href: v => `tel:${v.replace(/\s/g, '')}`,
    placeholder: '+49 30 123456',
    inputType: 'tel',
  },
  {
    id: 'location',
    label: 'Standort',
    icon: MapPin,
    getValue: locationLine,
    getEditValue: l => l.city?.trim() || undefined,
    patchKey: 'city',
    placeholder: 'z. B. Berlin',
  },
]

const INDUSTRY_ROW: RowDef = {
  id: 'industry',
  label: 'Branche',
  icon: Briefcase,
  getValue: l => l.industry?.trim() || undefined,
  patchKey: 'industry',
  placeholder: 'z. B. IT-Dienstleistung',
}

function patchForRow(row: RowDef, value: string): Partial<Lead> {
  if (!row.patchKey) return {}
  return { [row.patchKey]: value }
}

function draftForRow(row: RowDef, lead: LeadMetaSource, displayValue: string): string {
  return row.getEditValue?.(lead) ?? displayValue
}

type Props = {
  lead: LeadMetaSource
  leadId?: number
  editable?: boolean
  onLeadUpdated?: (lead: Lead) => void
  className?: string
  extended?: boolean
}

function MetaRow({
  row,
  lead,
  leadId,
  editable,
  onLeadUpdated,
}: {
  row: RowDef
  lead: LeadMetaSource
  leadId?: number
  editable?: boolean
  onLeadUpdated?: (lead: Lead) => void
}) {
  const raw = row.getValue(lead)
  const value = raw?.trim() || ''
  const href = value && row.href ? row.href(value) : undefined
  const text = value ? (row.display ? row.display(value) : value) : null
  const Icon = row.icon
  const canEdit = Boolean(editable && leadId && row.patchKey)

  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const openEdit = () => {
    setDraft(draftForRow(row, lead, value))
    setError(null)
    setEditing(true)
  }

  const closeEdit = () => {
    setEditing(false)
    setDraft('')
    setError(null)
  }

  const save = async () => {
    const trimmed = draft.trim()
    if (!trimmed || !leadId || !row.patchKey) return
    setBusy(true)
    setError(null)
    try {
      const updated = await api.updateLead(leadId, patchForRow(row, trimmed))
      onLeadUpdated?.(updated)
      closeEdit()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Speichern fehlgeschlagen')
    } finally {
      setBusy(false)
    }
  }

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      e.preventDefault()
      void save()
    }
    if (e.key === 'Escape') closeEdit()
  }

  return (
    <div className="lead-meta-keynote-row">
      <div className="lead-meta-keynote-label">
        <Icon className="w-3 h-3 shrink-0 opacity-50" strokeWidth={1.75} aria-hidden />
        <span>{row.label}</span>
      </div>
      <div className="lead-meta-keynote-main">
        <div className="lead-meta-keynote-body">
          {editing ? (
            <div className="lead-meta-keynote-edit">
              <input
                type={row.inputType || 'text'}
                className="lead-meta-keynote-input"
                placeholder={row.placeholder}
                value={draft}
                onChange={e => {
                  setDraft(e.target.value)
                  if (error) setError(null)
                }}
                onKeyDown={onKeyDown}
                disabled={busy}
                autoFocus
                aria-label={`${row.label} bearbeiten`}
              />
              <div className="lead-meta-keynote-edit-actions">
                <button
                  type="button"
                  className="lead-meta-keynote-save"
                  onClick={() => void save()}
                  disabled={busy || !draft.trim()}
                >
                  {busy ? <Loader2 className="w-3 h-3 animate-spin" /> : <Check className="w-3 h-3" strokeWidth={2.5} />}
                  Speichern
                </button>
                <button
                  type="button"
                  className="lead-meta-keynote-cancel"
                  onClick={closeEdit}
                  disabled={busy}
                >
                  Abbrechen
                </button>
              </div>
              {error && <p className="lead-meta-keynote-error">{error}</p>}
            </div>
          ) : text ? (
            href ? (
              <a
                href={href}
                target={row.id === 'website' ? '_blank' : undefined}
                rel={row.id === 'website' ? 'noopener noreferrer' : undefined}
                className="lead-meta-keynote-link break-all"
                title={value}
              >
                {text}
                {row.id === 'website' && (
                  <ExternalLink className="inline w-3 h-3 ml-1 opacity-40 align-middle" strokeWidth={1.75} />
                )}
              </a>
            ) : (
              <span className="lead-meta-keynote-value break-words" title={value}>{text}</span>
            )
          ) : (
            <span className="lead-meta-keynote-missing">—</span>
          )}
        </div>
        {canEdit && !editing && (
          <button
            type="button"
            className="lead-meta-keynote-pencil"
            onClick={openEdit}
            aria-label={`${row.label} bearbeiten`}
            title={`${row.label} bearbeiten`}
          >
            <Pencil className="w-3.5 h-3.5" strokeWidth={1.75} />
          </button>
        )}
        {canEdit && editing && (
          <button
            type="button"
            className="lead-meta-keynote-pencil lead-meta-keynote-pencil-active"
            onClick={closeEdit}
            disabled={busy}
            aria-label="Bearbeitung abbrechen"
          >
            <X className="w-3.5 h-3.5" strokeWidth={1.75} />
          </button>
        )}
      </div>
    </div>
  )
}

/** Branche im Profil-Modal — gleiche Stift-Logik. */
export function LeadIndustryField({
  leadId,
  industry,
  onLeadUpdated,
}: {
  leadId: number
  industry?: string | null
  onLeadUpdated?: (lead: Lead) => void
}) {
  return (
    <MetaRow
      row={INDUSTRY_ROW}
      lead={{ industry }}
      leadId={leadId}
      editable
      onLeadUpdated={onLeadUpdated}
    />
  )
}

function visibleRows(rows: RowDef[], lead: LeadMetaSource, editable: boolean, leadId?: number): RowDef[] {
  return rows.filter(row => {
    if (row.id !== 'contact_email') return true
    if (editable && leadId && row.showWhenEmpty) return true
    return Boolean(row.getValue(lead))
  })
}

export default function LeadMetaKeynote({
  lead,
  leadId,
  editable = false,
  onLeadUpdated,
  className = '',
  extended = false,
}: Props) {
  const rows = visibleRows(
    extended ? [...CORE_ROWS, ...EXTRA_ROWS] : CORE_ROWS,
    lead,
    editable,
    leadId,
  )

  return (
    <section
      className={`lead-meta-keynote ${className}`.trim()}
      aria-label="Kontaktdaten"
    >
      {rows.map(row => (
        <MetaRow
          key={row.id}
          row={row}
          lead={lead}
          leadId={leadId}
          editable={editable}
          onLeadUpdated={onLeadUpdated}
        />
      ))}
    </section>
  )
}
