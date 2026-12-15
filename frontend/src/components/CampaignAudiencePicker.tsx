import { useCallback, useEffect, useState } from 'react'
import {
  ChevronDown, Database, FolderOpen, List, Mail, Plus, Trash2, UserPlus, Users, X,
} from 'lucide-react'
import { api, Lead, LeadGroupSummary } from '../lib/api'
import CampaignDatabasePickerModal from './CampaignDatabasePickerModal'
import CampaignRecipientsModal from './CampaignRecipientsModal'
import ManualLeadForm from './ManualLeadForm'
import FancySelect from './FancySelect'
import KeynoteHint, { statusHintVariant } from './KeynoteHint'

export type AudienceMode = 'selected'

interface CampaignAudiencePickerProps {
  selectedLeadIds: number[]
  onSelectedLeadIdsChange: (ids: number[]) => void
}

function leadRecipientEmail(lead: Lead): string {
  return lead.contact_email || lead.email || ''
}

function recipientLabel(lead: Lead): string {
  const email = leadRecipientEmail(lead)
  const name = lead.contact_name || lead.geschaeftsfuehrer || lead.company_name
  if (name && email) return `${name} · ${email}`
  return email || name || `Lead #${lead.id}`
}

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export default function CampaignAudiencePicker({
  selectedLeadIds,
  onSelectedLeadIdsChange,
}: CampaignAudiencePickerProps) {
  const [recipientName, setRecipientName] = useState('')
  const [recipientEmail, setRecipientEmail] = useState('')
  const [selectedLeads, setSelectedLeads] = useState<Lead[]>([])
  const [adding, setAdding] = useState(false)
  const [msg, setMsg] = useState('')
  const [showNewLead, setShowNewLead] = useState(false)
  const [manualOpen, setManualOpen] = useState(false)
  const [leadGroups, setLeadGroups] = useState<LeadGroupSummary[]>([])
  const [selectedGroupId, setSelectedGroupId] = useState<number | ''>('')
  const [groupLoading, setGroupLoading] = useState(false)
  const [recipientsModalOpen, setRecipientsModalOpen] = useState(false)
  const [databasePickerOpen, setDatabasePickerOpen] = useState(false)

  useEffect(() => {
    api.getLeadGroups().then(setLeadGroups).catch(() => setLeadGroups([]))
  }, [])

  const selectedGroup = leadGroups.find(g => g.id === selectedGroupId)

  const addIds = (ids: number[]) => {
    const next = new Set([...selectedLeadIds, ...ids])
    onSelectedLeadIdsChange([...next])
  }

  const removeId = (id: number) => {
    onSelectedLeadIdsChange(selectedLeadIds.filter(x => x !== id))
  }

  const clearAllRecipients = () => {
    if (!selectedLeadIds.length) return
    onSelectedLeadIdsChange([])
    setMsg('Alle Empfänger aus der Liste entfernt.')
  }

  const loadSelected = useCallback(async () => {
    if (!selectedLeadIds.length) {
      setSelectedLeads([])
      return
    }
    try {
      const res = await api.getLeads({
        lead_ids: selectedLeadIds,
        page: 1,
        page_size: Math.max(selectedLeadIds.length, 1),
      })
      setSelectedLeads(res.items)
    } catch {
      setSelectedLeads([])
    }
  }, [selectedLeadIds])

  useEffect(() => {
    loadSelected()
  }, [loadSelected])

  const addManualRecipient = async () => {
    const name = recipientName.trim()
    const email = recipientEmail.trim().toLowerCase()
    if (!name) {
      setMsg('Bitte einen Namen eingeben — für die Anrede in der E-Mail (z. B. Max Mustermann).')
      return
    }
    if (!EMAIL_RE.test(email)) {
      setMsg('Bitte eine gültige E-Mail-Adresse eingeben.')
      return
    }
    const already = selectedLeads.some(
      l => leadRecipientEmail(l).toLowerCase() === email,
    )
    if (already) {
      setMsg('Diese E-Mail ist bereits in der Empfängerliste.')
      return
    }
    setAdding(true)
    setMsg('')
    try {
      const res = await api.ensureCampaignRecipients([{ email, display_name: name }])
      if (!res.leads.length) {
        setMsg('Empfänger konnte nicht hinzugefügt werden.')
        return
      }
      const lead = res.leads[0]
      addIds([lead.id])
      setRecipientName('')
      setRecipientEmail('')
      const hint = lead.created
        ? 'hinzugefügt — Anrede und Versand nutzen diesen Namen'
        : 'mit bestehendem Kontakt verknüpft'
      setMsg(`${name} · ${email} ${hint}.`)
    } catch (e: unknown) {
      setMsg(e instanceof Error ? e.message : 'Fehler beim Hinzufügen')
    } finally {
      setAdding(false)
    }
  }

  const addGroupMembers = async () => {
    if (selectedGroupId === '') {
      setMsg('Bitte zuerst eine Lead-Gruppe auswählen.')
      return
    }
    setGroupLoading(true)
    setMsg('Lade Gruppe…')
    try {
      const g = await api.getLeadGroup(selectedGroupId)
      if (!g.lead_ids.length) {
        setMsg(`„${g.name}“ hat noch keine Leads.`)
        return
      }
      const before = new Set(selectedLeadIds)
      addIds(g.lead_ids)
      const added = g.lead_ids.filter(id => !before.has(id)).length
      setMsg(
        `${added} Empfänger aus „${g.name}“ hinzugefügt` +
          (added < g.lead_ids.length ? ` (${g.lead_ids.length - added} waren schon dabei)` : '') +
          ` · ${g.stats.total} Leads in der Gruppe`,
      )
    } catch (e: unknown) {
      setMsg(e instanceof Error ? e.message : 'Gruppe konnte nicht geladen werden')
    } finally {
      setGroupLoading(false)
    }
  }

  const addFromDatabase = (ids: number[]) => {
    const before = new Set(selectedLeadIds)
    addIds(ids)
    const added = ids.filter(id => !before.has(id)).length
    setMsg(
      added > 0
        ? `${added.toLocaleString('de-DE')} Empfänger aus der Datenbank hinzugefügt.`
        : 'Auswahl war bereits in der Empfängerliste.',
    )
  }

  const recipientCount = selectedLeadIds.length

  return (
    <div className="fancy-card p-5 sm:p-6 space-y-5 border-brand-500/15">
      <div className="flex items-start gap-3">
        <div className="w-10 h-10 rounded-xl bg-brand-500/15 border border-brand-500/25 flex items-center justify-center shrink-0">
          <Users className="w-5 h-5 text-brand-400" />
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-[10px] uppercase tracking-widest text-brand-400/90 font-semibold">
            Zielgruppe
          </p>
          <h3 className="font-bold text-base text-slate-100 mt-0.5">Empfänger dieser Kampagne</h3>
          <p className="text-xs text-slate-500 mt-1.5 leading-relaxed max-w-2xl">
            Zuerst <strong className="text-slate-400 font-medium">Gruppe oder Datenbank</strong> — am
            schnellsten für viele Kontakte. Die Kampagne geht nur an die Liste unten.
          </p>
        </div>
        {recipientCount > 0 && (
          <div className="shrink-0 text-right">
            <p className="text-2xl font-bold text-brand-200 tabular-nums leading-none">
              {recipientCount.toLocaleString('de-DE')}
            </p>
            <p className="text-[10px] uppercase tracking-wider text-slate-500 mt-1">Empfänger</p>
          </div>
        )}
      </div>

      <div className="grid md:grid-cols-2 gap-3">
        <div className="domain-setup-step flex-col sm:flex-row sm:items-stretch !p-4 h-full">
          <div className="flex gap-3 w-full">
            <span className="domain-setup-step-num">1</span>
            <div className="flex-1 min-w-0 space-y-3">
              <div>
                <p className="domain-setup-step-title flex items-center gap-2">
                  <FolderOpen className="w-4 h-4 text-brand-400 shrink-0" />
                  Lead-Gruppe
                </p>
                <p className="domain-setup-step-text">
                  Gespeicherte Gruppe aus dem Leads-Bereich — alle Mitglieder auf einmal.
                </p>
              </div>
              <FancySelect
                className="w-full"
                value={selectedGroupId === '' ? '' : String(selectedGroupId)}
                onChange={v => setSelectedGroupId(v === '' ? '' : Number(v))}
                disabled={groupLoading || leadGroups.length === 0}
                placeholder={
                  leadGroups.length === 0
                    ? 'Keine Gruppen — unter Leads anlegen'
                    : 'Gruppe auswählen…'
                }
                emptyLabel="Keine Gruppen vorhanden"
                options={leadGroups.map(g => ({
                  value: String(g.id),
                  label: g.name,
                  hint: `${g.stats.total} Leads`,
                }))}
              />
              {selectedGroup && (
                <p className="text-[11px] text-slate-500">
                  {selectedGroup.stats.total.toLocaleString('de-DE')} Leads in „{selectedGroup.name}“
                </p>
              )}
              <button
                type="button"
                className="btn-primary text-sm w-full flex items-center justify-center gap-2"
                disabled={groupLoading || selectedGroupId === ''}
                onClick={addGroupMembers}
              >
                <Plus className="w-4 h-4" />
                {groupLoading ? 'Gruppe wird geladen…' : 'Gruppe zur Liste hinzufügen'}
              </button>
            </div>
          </div>
        </div>

        <div className="domain-setup-step flex-col sm:flex-row sm:items-stretch !p-4 h-full">
          <div className="flex gap-3 w-full">
            <span className="domain-setup-step-num">2</span>
            <div className="flex-1 min-w-0 space-y-3">
              <div>
                <p className="domain-setup-step-title flex items-center gap-2">
                  <Database className="w-4 h-4 text-brand-400 shrink-0" />
                  Aus Datenbank filtern
                </p>
                <p className="domain-setup-step-text">
                  Branche, Stadt, Tags — filtern, auswählen oder alle Treffer auf einmal.
                </p>
              </div>
              <button
                type="button"
                className="btn-primary text-sm w-full flex items-center justify-center gap-2"
                onClick={() => setDatabasePickerOpen(true)}
              >
                <Database className="w-4 h-4" />
                Datenbank öffnen &amp; auswählen
              </button>
              <p className="text-[11px] text-slate-600 text-center">
                Öffnet Filter-Dialog — du behältst die volle Kontrolle.
              </p>
            </div>
          </div>
        </div>
      </div>

      {msg && (
        <KeynoteHint variant={statusHintVariant(msg)} onDismiss={() => setMsg('')}>
          {msg}
        </KeynoteHint>
      )}

      {recipientCount > 0 ? (
        <div className="rounded-2xl border border-brand-500/25 bg-gradient-to-b from-brand-500/[0.07] to-slate-950/40 overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 border-b border-brand-500/15">
            <div className="flex items-center gap-2 min-w-0">
              <Mail className="w-4 h-4 text-brand-400 shrink-0" />
              <p className="text-sm font-semibold text-slate-100 truncate">
                Deine Empfängerliste
              </p>
              <span className="text-xs text-brand-300/90 tabular-nums shrink-0">
                ({recipientCount.toLocaleString('de-DE')})
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {selectedLeads.length < recipientCount && (
                <span className="text-[11px] text-slate-500">
                  Vorschau {selectedLeads.length.toLocaleString('de-DE')} /{' '}
                  {recipientCount.toLocaleString('de-DE')}
                </span>
              )}
              <button
                type="button"
                className="btn-secondary text-[11px] py-1.5 px-2.5 flex items-center gap-1.5 shrink-0"
                onClick={() => setRecipientsModalOpen(true)}
              >
                <List className="w-3.5 h-3.5" />
                Liste anzeigen
              </button>
              <button
                type="button"
                className="text-[11px] py-1.5 px-2.5 flex items-center gap-1.5 shrink-0 rounded-lg border border-red-500/30 text-red-300 hover:bg-red-500/10 transition-colors"
                onClick={clearAllRecipients}
              >
                <Trash2 className="w-3.5 h-3.5" />
                Alle löschen
              </button>
            </div>
          </div>
          <ul className="flex flex-wrap gap-2 p-4 max-h-[240px] overflow-y-auto pr-2">
            {selectedLeads.map(lead => (
              <li
                key={lead.id}
                className="flex items-center gap-2 text-xs pl-3 pr-1 py-1.5 rounded-full bg-brand-500/15 border border-brand-500/30 text-brand-100"
              >
                <span className="truncate max-w-[260px]">{recipientLabel(lead)}</span>
                <button
                  type="button"
                  className="p-1 rounded-full hover:bg-slate-800/80"
                  onClick={() => removeId(lead.id)}
                  aria-label="Entfernen"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              </li>
            ))}
            {selectedLeads.length < recipientCount && (
              <li className="text-xs text-slate-500 self-center w-full text-center py-2">
                +{(recipientCount - selectedLeads.length).toLocaleString('de-DE')} weitere werden
                geladen…
              </li>
            )}
          </ul>
        </div>
      ) : (
        <KeynoteHint variant="warning" storageKey="audience-no-recipients" title="Noch keine Empfänger">
          Schritt 1 oder 2 oben: <strong>Lead-Gruppe</strong> oder <strong>Datenbank</strong> wählen.
          Einzeln hinzufügen geht unten unter Schritt 3.
        </KeynoteHint>
      )}

      <div className="rounded-2xl border border-slate-800/80 bg-slate-950/30 overflow-hidden">
        <button
          type="button"
          className="w-full flex items-center justify-between gap-3 px-4 py-3.5 text-left hover:bg-slate-900/40 transition-colors"
          onClick={() => setManualOpen(v => !v)}
          aria-expanded={manualOpen}
        >
          <div className="flex items-center gap-3 min-w-0">
            <span className="domain-setup-step-num shrink-0">3</span>
            <div>
              <p className="text-sm font-semibold text-slate-200">
                Einzeln hinzufügen
                <span className="ml-2 text-[10px] uppercase tracking-wider text-slate-500 font-medium">
                  Optional
                </span>
              </p>
              <p className="text-xs text-slate-500 mt-0.5">
                Nur Name &amp; E-Mail — für Tests oder einzelne Kontakte ohne Gruppe.
              </p>
            </div>
          </div>
          <ChevronDown
            className={`w-5 h-5 text-slate-500 shrink-0 transition-transform ${manualOpen ? 'rotate-180' : ''}`}
          />
        </button>

        {manualOpen && (
          <div className="px-4 pb-4 pt-1 border-t border-slate-800/60 space-y-3">
            <div className="grid sm:grid-cols-2 gap-3">
              <div>
                <label className="text-[11px] text-slate-500 block mb-1.5 font-medium">
                  Name (für Anrede)
                </label>
                <input
                  className="input w-full text-sm"
                  placeholder="z. B. Max Mustermann"
                  value={recipientName}
                  onChange={e => setRecipientName(e.target.value)}
                  onKeyDown={e => {
                    if (e.key === 'Enter') {
                      e.preventDefault()
                      addManualRecipient()
                    }
                  }}
                />
              </div>
              <div>
                <label className="text-[11px] text-slate-500 block mb-1.5 font-medium">
                  E-Mail-Adresse
                </label>
                <input
                  className="input w-full text-sm"
                  type="email"
                  placeholder="kontakt@beispiel.de"
                  value={recipientEmail}
                  onChange={e => setRecipientEmail(e.target.value)}
                  onKeyDown={e => {
                    if (e.key === 'Enter') {
                      e.preventDefault()
                      addManualRecipient()
                    }
                  }}
                />
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                className="btn-secondary text-sm flex items-center gap-1.5"
                onClick={addManualRecipient}
                disabled={adding}
              >
                <Plus className="w-4 h-4" />
                {adding ? 'Wird hinzugefügt…' : 'Zur Liste hinzufügen'}
              </button>
              <button
                type="button"
                className="text-xs text-brand-400 hover:underline flex items-center gap-1"
                onClick={() => setShowNewLead(v => !v)}
              >
                <UserPlus className="w-3.5 h-3.5" />
                {showNewLead ? 'Vollständigen Lead schließen' : 'Vollständigen Lead anlegen'}
              </button>
            </div>
            {showNewLead && (
              <ManualLeadForm
                onCreated={lead => {
                  addIds([lead.id])
                  setShowNewLead(false)
                  setMsg(`${recipientLabel(lead)} angelegt und ausgewählt.`)
                }}
              />
            )}
          </div>
        )}
      </div>

      <CampaignDatabasePickerModal
        open={databasePickerOpen}
        onClose={() => setDatabasePickerOpen(false)}
        existingLeadIds={selectedLeadIds}
        onAdd={addFromDatabase}
      />

      <CampaignRecipientsModal
        open={recipientsModalOpen}
        onClose={() => setRecipientsModalOpen(false)}
        selectedLeadIds={selectedLeadIds}
        selectedLeads={selectedLeads}
        onRemove={removeId}
        onClearAll={clearAllRecipients}
      />
    </div>
  )
}
