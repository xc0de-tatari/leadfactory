import { useCallback, useEffect, useRef, useState } from 'react'
import {
  Archive, Ban, Building2, Camera, Globe, Mail, Plus, ScrollText, Shield, Trash2, User, Users, X,
  ToggleLeft, ToggleRight, Loader2,
} from 'lucide-react'
import WorkspaceAuditSection from './enterprise/WorkspaceAuditSection'
import WorkspaceTeamSection from './enterprise/WorkspaceTeamSection'
import { useAuthOptional } from './enterprise/AuthProvider'
import { isJwtMode } from '../lib/auth'
import {
  api,
  EmailSender,
  EmailSuppressionItem,
  OutreachRule,
  resolveAvatarUrl,
  WorkspaceSettingsBundle,
} from '../lib/api'
import OutreachSendingSetup from './OutreachSendingSetup'
import { useOutreachActiveSender } from '../hooks/useOutreachActiveSender'
import LostLeadsArchive from './LostLeadsArchive'
import AvatarCropModal from './AvatarCropModal'
import WorkspaceBillingStrip from './WorkspaceBillingStrip'

type Section = 'profile' | 'company' | 'team' | 'domains' | 'rules' | 'blacklist' | 'archive' | 'audit'

type Props = {
  open: boolean
  onClose: () => void
  onOwnerChange?: (owner: { display_name: string; avatar_url?: string | null }) => void
}

const SECTIONS: { id: Section; label: string; icon: React.ElementType }[] = [
  { id: 'profile', label: 'Profil', icon: User },
  { id: 'company', label: 'Unternehmen', icon: Building2 },
  { id: 'team', label: 'Team', icon: Users },
  { id: 'domains', label: 'Domain & E-Mail', icon: Globe },
  { id: 'rules', label: 'Erkennungsregeln', icon: Shield },
  { id: 'blacklist', label: 'Blacklist', icon: Ban },
  { id: 'archive', label: 'Archiv', icon: Archive },
  { id: 'audit', label: 'Audit-Log', icon: ScrollText },
]

const RULE_KIND_LABELS: Record<OutreachRule['rule_kind'], string> = {
  auto_reply: 'Auto-Reply',
  bounce: 'Bounce',
  blacklist_email: 'Blacklist (E-Mail)',
  blacklist_domain: 'Blacklist (Domain)',
}

function initials(name: string) {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase()
  return (parts[0]?.slice(0, 2) || '?').toUpperCase()
}

function applyBundle(
  b: WorkspaceSettingsBundle,
  setters: {
    setBundle: (b: WorkspaceSettingsBundle) => void
    setDisplayName: (n: string) => void
    setAvatarUrl: (u: string) => void
    setCompany: (c: WorkspaceSettingsBundle['workspace']) => void
    setRules: (r: OutreachRule[]) => void
  },
  onOwnerChange?: Props['onOwnerChange'],
) {
  setters.setBundle(b)
  setters.setDisplayName(b.owner.display_name || '')
  setters.setAvatarUrl(b.owner.avatar_url || '')
  setters.setCompany(b.workspace)
  setters.setRules(b.rules)
  onOwnerChange?.({
    display_name: b.owner.display_name,
    avatar_url: b.owner.avatar_url,
  })
}

export default function WorkspaceSettingsModal({ open, onClose, onOwnerChange }: Props) {
  const auth = useAuthOptional()
  const [section, setSection] = useState<Section>('profile')
  const [bundle, setBundle] = useState<WorkspaceSettingsBundle | null>(null)
  const [bundleLoading, setBundleLoading] = useState(false)
  const [sectionLoading, setSectionLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [cropOpen, setCropOpen] = useState(false)

  const [displayName, setDisplayName] = useState('')
  const [avatarUrl, setAvatarUrl] = useState('')
  const [company, setCompany] = useState<WorkspaceSettingsBundle['workspace'] | null>(null)

  const [senders, setSenders] = useState<EmailSender[]>([])
  const [sendersPanel, setSendersPanel] = useState<'account' | 'domains'>('account')
  const { activeSender, selectSender } = useOutreachActiveSender(senders)
  const [rules, setRules] = useState<OutreachRule[]>([])
  const [suppressions, setSuppressions] = useState<EmailSuppressionItem[]>([])
  const [archivedCount, setArchivedCount] = useState(0)

  const [newRuleKind, setNewRuleKind] = useState<OutreachRule['rule_kind']>('auto_reply')
  const [newRuleLabel, setNewRuleLabel] = useState('')
  const [newRulePattern, setNewRulePattern] = useState('')
  const [newBlEmail, setNewBlEmail] = useState('')
  const [newBlNote, setNewBlNote] = useState('')

  const onOwnerChangeRef = useRef(onOwnerChange)
  onOwnerChangeRef.current = onOwnerChange

  const sendersLoadedRef = useRef(false)
  const suppressionsLoadedRef = useRef(false)

  const loadBundle = useCallback(async () => {
    setBundleLoading(true)
    setMessage(null)
    try {
      const b = await api.getWorkspaceSettings()
      applyBundle(
        b,
        { setBundle, setDisplayName, setAvatarUrl, setCompany, setRules },
        onOwnerChangeRef.current,
      )
    } catch (e) {
      setMessage(e instanceof Error ? e.message : 'Einstellungen konnten nicht geladen werden')
    } finally {
      setBundleLoading(false)
    }
  }, [])

  const loadSenders = useCallback(async () => {
    setSectionLoading(true)
    try {
      setSenders(await api.getEmailSenders())
      sendersLoadedRef.current = true
    } catch {
      setSenders([])
    } finally {
      setSectionLoading(false)
    }
  }, [])

  const loadSuppressions = useCallback(async () => {
    setSectionLoading(true)
    try {
      setSuppressions(await api.getEmailSuppressions())
      suppressionsLoadedRef.current = true
    } catch {
      setSuppressions([])
    } finally {
      setSectionLoading(false)
    }
  }, [])

  useEffect(() => {
    if (!open) {
      sendersLoadedRef.current = false
      suppressionsLoadedRef.current = false
      return
    }
    loadBundle()
  }, [open, loadBundle])

  useEffect(() => {
    if (!open || bundleLoading) return
    if (section === 'domains' && !sendersLoadedRef.current) loadSenders()
    if (section === 'blacklist' && !suppressionsLoadedRef.current) loadSuppressions()
  }, [open, section, bundleLoading, loadSenders, loadSuppressions])

  const saveProfile = async () => {
    setSaving(true)
    setMessage(null)
    try {
      const b = await api.patchOwnerProfile({ display_name: displayName.trim() })
      applyBundle(
        b,
        { setBundle, setDisplayName, setAvatarUrl, setCompany, setRules },
        onOwnerChangeRef.current,
      )
      setMessage('Profil gespeichert.')
    } catch (e) {
      setMessage(e instanceof Error ? e.message : 'Speichern fehlgeschlagen')
    } finally {
      setSaving(false)
    }
  }

  const onAvatarCropped = async (blob: Blob) => {
    setSaving(true)
    setMessage(null)
    try {
      const b = await api.uploadOwnerAvatar(blob)
      applyBundle(
        b,
        { setBundle, setDisplayName, setAvatarUrl, setCompany, setRules },
        onOwnerChangeRef.current,
      )
      setMessage('Profilbild gespeichert.')
    } catch (e) {
      setMessage(e instanceof Error ? e.message : 'Upload fehlgeschlagen')
    } finally {
      setSaving(false)
    }
  }

  const removeAvatar = async () => {
    if (!confirm('Profilbild entfernen?')) return
    setSaving(true)
    try {
      const b = await api.deleteOwnerAvatar()
      applyBundle(
        b,
        { setBundle, setDisplayName, setAvatarUrl, setCompany, setRules },
        onOwnerChangeRef.current,
      )
      setMessage('Profilbild entfernt.')
    } catch (e) {
      setMessage(e instanceof Error ? e.message : 'Fehler')
    } finally {
      setSaving(false)
    }
  }

  const saveCompany = async () => {
    if (!company) return
    setSaving(true)
    setMessage(null)
    try {
      const b = await api.patchWorkspaceCompany(company)
      setBundle(b)
      setCompany(b.workspace)
      setMessage('Unternehmensdaten gespeichert.')
    } catch (e) {
      setMessage(e instanceof Error ? e.message : 'Speichern fehlgeschlagen')
    } finally {
      setSaving(false)
    }
  }

  const addRule = async () => {
    if (!newRuleLabel.trim() || !newRulePattern.trim()) return
    setSaving(true)
    try {
      const r = await api.createOutreachRule({
        rule_kind: newRuleKind,
        label: newRuleLabel.trim(),
        pattern: newRulePattern.trim(),
      })
      setRules(prev => [...prev, r])
      setNewRuleLabel('')
      setNewRulePattern('')
      setMessage('Regel angelegt.')
    } catch (e) {
      setMessage(e instanceof Error ? e.message : 'Regel konnte nicht angelegt werden')
    } finally {
      setSaving(false)
    }
  }

  const toggleRule = async (rule: OutreachRule) => {
    try {
      const updated = await api.updateOutreachRule(rule.id, { enabled: !rule.enabled })
      setRules(prev => prev.map(r => (r.id === rule.id ? updated : r)))
    } catch {
      /* ignore */
    }
  }

  const deleteRule = async (id: number) => {
    if (!confirm('Regel wirklich löschen?')) return
    await api.deleteOutreachRule(id)
    setRules(prev => prev.filter(r => r.id !== id))
  }

  const addSuppression = async () => {
    if (!newBlEmail.trim()) return
    setSaving(true)
    try {
      const row = await api.addEmailSuppression({
        email: newBlEmail.trim(),
        note: newBlNote.trim() || undefined,
      })
      setSuppressions(prev => [row, ...prev])
      setNewBlEmail('')
      setNewBlNote('')
      setMessage('Zur Blacklist hinzugefügt.')
    } catch (e) {
      setMessage(e instanceof Error ? e.message : 'Fehler')
    } finally {
      setSaving(false)
    }
  }

  if (!open) return null

  const ownerName = bundle?.owner.display_name || displayName || 'Workspace'
  const avatarSrc = resolveAvatarUrl(avatarUrl)
  const showSectionSpinner = sectionLoading && !bundleLoading

  return (
    <>
      <div
        className="fixed inset-0 bg-black/70 backdrop-blur-md z-[60] flex items-center justify-center p-4"
        onClick={onClose}
      >
        <div
          className="fancy-modal fancy-fade-in w-full max-w-5xl max-h-[92vh] overflow-hidden flex flex-col"
          onClick={e => e.stopPropagation()}
        >
          <div className="flex items-start justify-between gap-4 mb-4 shrink-0">
            <div className="flex items-center gap-3">
              {avatarSrc ? (
                <img
                  src={avatarSrc}
                  alt=""
                  className="w-11 h-11 rounded-full object-cover ring-2 ring-brand-500/40"
                />
              ) : (
                <div className="w-11 h-11 rounded-full bg-brand-600/25 flex items-center justify-center text-sm font-bold text-brand-200 ring-2 ring-brand-500/30">
                  {initials(ownerName)}
                </div>
              )}
              <div>
                <p className="text-lg font-bold text-white">{ownerName}</p>
                <p className="text-xs text-slate-500">
                  {bundle?.tenant_name || 'Workspace'} · Einstellungen
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="p-2 rounded-xl hover:bg-slate-800/80 text-slate-500 hover:text-slate-300"
              aria-label="Schließen"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {message && (
            <p
              className={`text-sm mb-3 shrink-0 ${
                message.includes('fehl') || message.includes('nicht') ? 'text-red-300' : 'text-emerald-300'
              }`}
            >
              {message}
            </p>
          )}

          <div className="flex flex-col sm:flex-row gap-4 min-h-0 flex-1">
            <nav className="shrink-0 flex sm:flex-col gap-1 overflow-x-auto sm:w-44 pb-1 sm:pb-0">
              {SECTIONS.map(({ id, label, icon: Icon }) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => {
                    setSection(id)
                    setMessage(null)
                  }}
                  className={`flex items-center gap-2 px-3 py-2 rounded-xl text-sm whitespace-nowrap transition-colors ${
                    section === id
                      ? 'bg-brand-600/20 text-brand-200 border border-brand-500/30'
                      : 'text-slate-400 hover:bg-slate-800/60 border border-transparent'
                  }`}
                >
                  <Icon className="w-4 h-4 shrink-0" />
                  {label}
                  {id === 'archive' && archivedCount > 0 && (
                    <span className="ml-auto text-[10px] bg-slate-700 px-1.5 rounded-full">{archivedCount}</span>
                  )}
                  {id === 'blacklist' && bundle && bundle.suppression_count > 0 && section !== 'blacklist' && (
                    <span className="ml-auto text-[10px] bg-slate-700 px-1.5 rounded-full">
                      {bundle.suppression_count}
                    </span>
                  )}
                </button>
              ))}
            </nav>

            <div className="flex-1 overflow-y-auto pr-1 min-h-0 rounded-2xl border border-slate-800/80 bg-slate-950/40 p-4 sm:p-5">
              {bundleLoading && (
                <div className="flex items-center gap-2 text-slate-500 text-sm py-8">
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Einstellungen laden…
                </div>
              )}

              {!bundleLoading && showSectionSpinner && (
                <div className="flex items-center gap-2 text-slate-500 text-sm py-4 mb-2">
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Bereich laden…
                </div>
              )}

              {!bundleLoading && section === 'profile' && (
                <div className="space-y-5 max-w-md">
                  <WorkspaceBillingStrip />
                  <h3 className="text-sm font-semibold text-slate-300">Workspace-Inhaber</h3>

                  <div className="flex flex-wrap items-center gap-4">
                    <div className="relative shrink-0">
                      {avatarSrc ? (
                        <img
                          src={avatarSrc}
                          alt=""
                          className="w-20 h-20 rounded-full object-cover ring-2 ring-brand-500/35"
                        />
                      ) : (
                        <div className="w-20 h-20 rounded-full bg-brand-600/25 flex items-center justify-center text-xl font-bold text-brand-200 ring-2 ring-brand-500/30">
                          {initials(displayName || ownerName)}
                        </div>
                      )}
                    </div>
                    <div className="flex flex-col gap-2">
                      <button
                        type="button"
                        className="btn-primary text-sm flex items-center gap-2"
                        disabled={saving}
                        onClick={() => setCropOpen(true)}
                      >
                        <Camera className="w-4 h-4" />
                        Bild hochladen & zuschneiden
                      </button>
                      {avatarSrc && (
                        <button
                          type="button"
                          className="btn-secondary text-xs text-red-300/90"
                          disabled={saving}
                          onClick={removeAvatar}
                        >
                          Bild entfernen
                        </button>
                      )}
                    </div>
                  </div>
                  <p className="text-xs text-slate-500">
                    Rundes Profilbild oben rechts in der App. Ziehen und Zoomen im Zuschneider.
                  </p>

                  <label className="block text-xs text-slate-500">Anzeigename</label>
                  <input className="input" value={displayName} onChange={e => setDisplayName(e.target.value)} />
                  <button type="button" className="btn-primary text-sm" disabled={saving} onClick={saveProfile}>
                    {saving ? 'Speichern…' : 'Profil speichern'}
                  </button>
                  {isJwtMode() && auth?.me?.email && (
                    <p className="text-xs text-slate-500 pt-2">
                      Angemeldet als {auth.me.email}
                      {auth.me.tenant.role && (
                        <span className="text-slate-600"> · {auth.me.tenant.role}</span>
                      )}
                    </p>
                  )}
                  {isJwtMode() && auth && (
                    <button
                      type="button"
                      className="btn-secondary text-xs text-red-300/90 mt-2"
                      onClick={() => auth.signOut()}
                    >
                      Abmelden
                    </button>
                  )}
                </div>
              )}

              {!bundleLoading && section === 'company' && company && (
                <div className="space-y-4 max-w-lg">
                  <h3 className="text-sm font-semibold text-slate-300">Unternehmensdaten</h3>
                  <input
                    className="input"
                    placeholder="Firmenname"
                    value={company.company_name || ''}
                    onChange={e => setCompany({ ...company, company_name: e.target.value })}
                  />
                  <input
                    className="input"
                    placeholder="E-Mail"
                    value={company.company_email || ''}
                    onChange={e => setCompany({ ...company, company_email: e.target.value })}
                  />
                  <input
                    className="input"
                    placeholder="Telefon"
                    value={company.company_phone || ''}
                    onChange={e => setCompany({ ...company, company_phone: e.target.value })}
                  />
                  <input
                    className="input"
                    placeholder="Straße"
                    value={company.company_street || ''}
                    onChange={e => setCompany({ ...company, company_street: e.target.value })}
                  />
                  <div className="grid grid-cols-2 gap-2">
                    <input
                      className="input"
                      placeholder="PLZ"
                      value={company.company_postal_code || ''}
                      onChange={e => setCompany({ ...company, company_postal_code: e.target.value })}
                    />
                    <input
                      className="input"
                      placeholder="Ort"
                      value={company.company_city || ''}
                      onChange={e => setCompany({ ...company, company_city: e.target.value })}
                    />
                  </div>
                  <input
                    className="input"
                    placeholder="Land"
                    value={company.company_country || ''}
                    onChange={e => setCompany({ ...company, company_country: e.target.value })}
                  />

                  <div className="pt-4 border-t border-slate-800 space-y-3">
                    <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Insight · Automatik</p>
                    <label className="flex items-center justify-between gap-3 cursor-pointer">
                      <span className="text-sm text-slate-300">Bei Auto-Reply automatisch blacklisten</span>
                      <button
                        type="button"
                        onClick={() =>
                          setCompany({
                            ...company,
                            auto_blacklist_on_auto_reply: !company.auto_blacklist_on_auto_reply,
                          })
                        }
                      >
                        {company.auto_blacklist_on_auto_reply ? (
                          <ToggleRight className="w-8 h-8 text-brand-400" />
                        ) : (
                          <ToggleLeft className="w-8 h-8 text-slate-500" />
                        )}
                      </button>
                    </label>
                    <label className="flex items-center justify-between gap-3 cursor-pointer">
                      <span className="text-sm text-slate-300">Bei Bounce automatisch blacklisten</span>
                      <button
                        type="button"
                        onClick={() =>
                          setCompany({
                            ...company,
                            auto_blacklist_on_bounce: !company.auto_blacklist_on_bounce,
                          })
                        }
                      >
                        {company.auto_blacklist_on_bounce ? (
                          <ToggleRight className="w-8 h-8 text-brand-400" />
                        ) : (
                          <ToggleLeft className="w-8 h-8 text-slate-500" />
                        )}
                      </button>
                    </label>
                  </div>

                  <button type="button" className="btn-primary text-sm" disabled={saving} onClick={saveCompany}>
                    {saving ? 'Speichern…' : 'Unternehmen speichern'}
                  </button>
                </div>
              )}

              {!bundleLoading && section === 'domains' && !sectionLoading && (
                <div className="outreach-settings-shell">
                  <p className="text-sm text-slate-500 mb-6 text-center max-w-xl mx-auto">
                    Versand-Domain (SPF/DKIM) und Absender — angebunden an Resend und Kampagnen-Versand.
                  </p>
                  <OutreachSendingSetup
                    senders={senders}
                    onSendersChange={() => {
                      sendersLoadedRef.current = false
                      loadSenders()
                    }}
                    activeSender={activeSender}
                    panelMode={sendersPanel}
                    onPanelModeChange={setSendersPanel}
                    onSelectSender={selectSender}
                  />
                </div>
              )}

              {!bundleLoading && section === 'rules' && (
                <div className="space-y-4">
                  <p className="text-sm text-slate-500">
                    Regeln werden beim Kampagnen-Scan und bei der Lead-Einschreibung angewendet (Regex).
                  </p>
                  <ul className="space-y-2">
                    {rules.map(rule => (
                      <li
                        key={rule.id}
                        className="fancy-card p-3 flex flex-wrap items-start gap-3 justify-between"
                      >
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="text-xs uppercase text-brand-400/90">
                              {RULE_KIND_LABELS[rule.rule_kind]}
                            </span>
                            <span className="font-medium text-sm">{rule.label}</span>
                          </div>
                          <code className="text-xs text-slate-500 break-all block mt-1">{rule.pattern}</code>
                        </div>
                        <div className="flex items-center gap-2 shrink-0">
                          <button type="button" onClick={() => toggleRule(rule)}>
                            {rule.enabled ? (
                              <ToggleRight className="w-7 h-7 text-emerald-400" />
                            ) : (
                              <ToggleLeft className="w-7 h-7 text-slate-500" />
                            )}
                          </button>
                          <button
                            type="button"
                            className="p-1.5 text-slate-500 hover:text-red-400"
                            onClick={() => deleteRule(rule.id)}
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                      </li>
                    ))}
                  </ul>

                  <div className="fancy-card p-4 space-y-3 border-dashed border-slate-700">
                    <p className="text-xs font-semibold text-slate-400 uppercase">Neue Regel</p>
                    <select
                      className="input"
                      value={newRuleKind}
                      onChange={e => setNewRuleKind(e.target.value as OutreachRule['rule_kind'])}
                    >
                      {(Object.keys(RULE_KIND_LABELS) as OutreachRule['rule_kind'][]).map(k => (
                        <option key={k} value={k}>
                          {RULE_KIND_LABELS[k]}
                        </option>
                      ))}
                    </select>
                    <input
                      className="input"
                      placeholder="Bezeichnung"
                      value={newRuleLabel}
                      onChange={e => setNewRuleLabel(e.target.value)}
                    />
                    <input
                      className="input font-mono text-sm"
                      placeholder="Regex-Muster"
                      value={newRulePattern}
                      onChange={e => setNewRulePattern(e.target.value)}
                    />
                    <button
                      type="button"
                      className="btn-primary text-sm flex items-center gap-2"
                      disabled={saving}
                      onClick={addRule}
                    >
                      <Plus className="w-4 h-4" />
                      Regel hinzufügen
                    </button>
                  </div>
                </div>
              )}

              {!bundleLoading && section === 'blacklist' && !sectionLoading && (
                <div className="space-y-4">
                  <p className="text-sm text-slate-500 flex items-center gap-2">
                    <Mail className="w-4 h-4" />
                    Gesperrte Adressen — kein weiterer Outreach.
                  </p>
                  <div className="flex flex-wrap gap-2">
                    <input
                      className="input flex-1 min-w-[180px]"
                      placeholder="E-Mail sperren"
                      value={newBlEmail}
                      onChange={e => setNewBlEmail(e.target.value)}
                    />
                    <input
                      className="input flex-1 min-w-[140px]"
                      placeholder="Notiz (optional)"
                      value={newBlNote}
                      onChange={e => setNewBlNote(e.target.value)}
                    />
                    <button type="button" className="btn-primary text-sm" disabled={saving} onClick={addSuppression}>
                      Hinzufügen
                    </button>
                  </div>
                  <ul className="space-y-1 max-h-64 overflow-y-auto">
                    {suppressions.map(s => (
                      <li
                        key={s.id}
                        className="flex items-center justify-between gap-2 py-2 px-3 rounded-lg bg-slate-900/60 text-sm"
                      >
                        <div>
                          <span className="text-slate-200">{s.email}</span>
                          <span className="text-xs text-slate-500 ml-2">{s.reason}</span>
                        </div>
                        <button
                          type="button"
                          className="text-slate-500 hover:text-red-400 p-1"
                          onClick={async () => {
                            await api.deleteEmailSuppression(s.id)
                            setSuppressions(prev => prev.filter(x => x.id !== s.id))
                          }}
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </li>
                    ))}
                    {suppressions.length === 0 && (
                      <p className="text-sm text-slate-500 py-4">Keine Einträge.</p>
                    )}
                  </ul>
                </div>
              )}

              {!bundleLoading && section === 'archive' && (
                <LostLeadsArchive onCountChange={setArchivedCount} />
              )}

              {!bundleLoading && section === 'team' && (
                <WorkspaceTeamSection active={section === 'team'} />
              )}

              {!bundleLoading && section === 'audit' && (
                <WorkspaceAuditSection active={section === 'audit'} />
              )}
            </div>
          </div>
        </div>
      </div>

      <AvatarCropModal open={cropOpen} onClose={() => setCropOpen(false)} onCropped={onAvatarCropped} />
    </>
  )
}
