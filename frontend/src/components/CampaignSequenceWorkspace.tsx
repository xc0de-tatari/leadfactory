import { useCallback, useMemo, useState, type ComponentType, type ReactNode } from 'react'
import {
  Building2, Clock, Eye, FileText, Mail, MessageSquare, Plus, UserCircle, X,
} from 'lucide-react'
import {
  EmailCampaignStep, EmailPreviewResult, EmailSender, Lead,
} from '../lib/api'
import {
  mergeBodyHtml,
  splitBodyHtml,
  type EmailBodySections,
} from '../lib/emailTemplates'
import {
  applySenderSignatureToBody,
  buildSignatureStorage,
  isSignatureEnabled,
  parseSignatureHtml,
  setSignatureEnabled,
  saveSignatureImagePrefs,
  SIG_SIZE_DEFAULT,
} from '../lib/campaignSignature'
import { repairComposeHtml } from '../lib/emailComposerText'
import { notifySuccess } from '../lib/notify'
import KeynoteHint from './KeynoteHint'
import EmailComposerToolbar from './campaign/EmailComposerToolbar'
import EmailSectionEditor from './campaign/EmailSectionEditor'
import { useFieldCursorInsert } from './campaign/useFieldCursorInsert'
import SignatureImageEditor, { mergeImgboxIntoSignature } from './campaign/SignatureImageEditor'
import ImgboxGuideModal from './campaign/ImgboxGuideModal'
import ImgboxPasteModal from './campaign/ImgboxPasteModal'

type Props = {
  steps: EmailCampaignStep[]
  activeStep: number
  onActiveStepChange: (index: number) => void
  onAddStep: () => void
  onRemoveStep: (index: number) => void
  currentStep: EmailCampaignStep
  onUpdateStep: (patch: Partial<EmailCampaignStep>) => void
  windowStart: string
  windowEnd: string
  maxPerDay: number
  onWindowStart: (v: string) => void
  onWindowEnd: (v: string) => void
  onMaxPerDay: (v: number) => void
  senders: EmailSender[]
  selectedSenderIds: number[]
  onSenderIdsChange: (ids: number[]) => void
  onOpenSenders: () => void
  leadSearch: string
  onLeadSearch: (q: string) => void
  previewLead: Lead | null
  previewRecipients: Lead[]
  onPreviewLeadChange: (leadId: number) => void
  preview: EmailPreviewResult | null
  previewError: string | null
  salutationBadge: ReactNode
}

function previewLeadLabel(lead: Lead): string {
  const email = lead.contact_email || lead.email || ''
  const name = lead.contact_name || lead.geschaeftsfuehrer || lead.company_name
  if (name && email) return `${name} · ${email}`
  return email || name || `Lead #${lead.id}`
}

function SectionLabel({
  icon: Icon,
  title,
  hint,
  step,
}: {
  icon: ComponentType<{ className?: string }>
  title: string
  hint: string
  step?: string
}) {
  return (
    <div className="flex items-start gap-3 mb-3">
      <div className="w-9 h-9 rounded-xl bg-brand-500/15 border border-brand-500/25 flex items-center justify-center shrink-0">
        <Icon className="w-4 h-4 text-brand-400" />
      </div>
      <div>
        {step && (
          <span className="text-[10px] uppercase tracking-widest text-brand-400/90 font-semibold">
            {step}
          </span>
        )}
        <p className="font-semibold text-sm text-slate-100">{title}</p>
        <p className="text-xs text-slate-500 mt-0.5 leading-relaxed">{hint}</p>
      </div>
    </div>
  )
}

export default function CampaignSequenceWorkspace({
  steps,
  activeStep,
  onActiveStepChange,
  onAddStep,
  onRemoveStep,
  currentStep,
  onUpdateStep,
  windowStart,
  windowEnd,
  maxPerDay,
  onWindowStart,
  onWindowEnd,
  onMaxPerDay,
  senders,
  selectedSenderIds,
  onSenderIdsChange,
  onOpenSenders,
  leadSearch,
  onLeadSearch,
  previewLead,
  previewRecipients,
  onPreviewLeadChange,
  preview,
  previewError,
  salutationBadge,
}: Props) {
  const [htmlModes, setHtmlModes] = useState<Record<string, boolean>>({})
  const [pasteOpen, setPasteOpen] = useState(false)
  const [guideOpen, setGuideOpen] = useState(false)

  const bodyHtml = currentStep.body_html ?? ''
  const sections = useMemo(() => splitBodyHtml(bodyHtml), [bodyHtml])
  const signatureOn = isSignatureEnabled(bodyHtml)

  const htmlKey = (sec: keyof EmailBodySections) => `${activeStep}-${sec}`

  const setSections = (patch: Partial<EmailBodySections>) => {
    const next = { ...sections, ...patch }
    onUpdateStep({ body_html: mergeBodyHtml(next) })
  }

  const toggleHtml = (sec: keyof EmailBodySections) => {
    const k = htmlKey(sec)
    const leavingHtml = !!htmlModes[k]
    if (leavingHtml) {
      if (sec === 'signatur') {
        const p = parseSignatureHtml(sections.signatur)
        setSections({
          signatur: buildSignatureStorage(p.image, repairComposeHtml(p.textHtml)),
        })
      } else {
        setSections({ [sec]: repairComposeHtml(sections[sec]) })
      }
    }
    setHtmlModes(prev => ({ ...prev, [k]: !prev[k] }))
  }

  const openImgboxFlow = useCallback(() => setGuideOpen(true), [])

  const insertImageUrl = (url: string) => {
    const next = mergeImgboxIntoSignature(sections.signatur, url)
    setSections({ signatur: next })
    saveSignatureImagePrefs({ url, sizePx: SIG_SIZE_DEFAULT })
    notifySuccess('Logo neben der Signatur eingefügt — Größe unten anpassen')
  }

  const subjectCursor = useFieldCursorInsert<HTMLInputElement>()

  const insertSubjectPlaceholder = (key: string) => {
    subjectCursor.insertPlaceholder(
      currentStep.subject ?? '',
      key,
      subject => onUpdateStep({ subject }),
    )
  }

  const toggleSignature = () => {
    onUpdateStep({ body_html: setSignatureEnabled(bodyHtml, !signatureOn) })
  }

  const sendersWithSignature = senders.filter(
    s => s.has_signature || (s.signature_html || '').trim().length > 0,
  )
  const selectedWithSignature = sendersWithSignature.filter(s =>
    selectedSenderIds.includes(s.id),
  )

  const applySenderSignature = (senderId: number) => {
    const s = senders.find(x => x.id === senderId)
    if (!s?.signature_html?.trim()) return
    onUpdateStep({
      body_html: applySenderSignatureToBody(bodyHtml, s.signature_html),
    })
    notifySuccess(`Signatur von ${s.from_name || s.from_email} übernommen`)
  }

  return (
    <div className="space-y-6 max-w-none w-full">
      <div className="flex flex-wrap items-center gap-3">
        <span className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold shrink-0">
          Sequenz
        </span>
        <div className="glass-tabs flex-wrap">
          {steps.map((s, i) => (
            <div
              key={i}
              className={`flex items-center gap-0.5 rounded-xl transition-all duration-200 ${
                i === activeStep ? 'glass-tab-active' : 'glass-tab-inactive'
              }`}
            >
              <button
                type="button"
                onClick={() => onActiveStepChange(i)}
                className="flex items-center gap-2 px-4 py-2.5 text-sm font-medium"
              >
                <Mail className="w-3.5 h-3.5" />
                Runde {s.step_order}
                {s.delay_days > 0 && (
                  <span className="opacity-70 text-[10px]">+{s.delay_days}d</span>
                )}
              </button>
              {steps.length > 1 && (
                <button
                  type="button"
                  className="p-1.5 mr-1.5 rounded-lg opacity-70 hover:opacity-100 hover:bg-black/15 transition-all"
                  onClick={() => onRemoveStep(i)}
                  aria-label={`Runde ${s.step_order} löschen`}
                  title="Runde löschen"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          ))}
          <button type="button" onClick={onAddStep} className="glass-tab glass-tab-inactive" title="Weitere Runde">
            <Plus className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      <div className="fancy-card p-6 sm:p-8 space-y-8 border-brand-500/10">
        <div>
          <div className="keynote-kicker mb-1">
            <FileText className="w-4 h-4" />
            E-Mail-Inhalt
          </div>
          <h3 className="text-xl font-bold text-white tracking-tight">
            Runde {currentStep.step_order}
            <span className="text-slate-500 font-normal text-base ml-2">— Betreff &amp; Nachricht</span>
          </h3>
        </div>

        <div className="rounded-2xl border border-slate-800/80 bg-slate-950/40 overflow-visible">
          <div className="px-3 py-2 border-b border-slate-800/60">
            <span className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">
              Betreffzeile
            </span>
          </div>
          <input
            {...subjectCursor.bindCursor}
            className="w-full bg-transparent border-0 px-4 py-3 text-base text-slate-100 placeholder-slate-600 focus:ring-0 focus:outline-none"
            value={currentStep.subject ?? ''}
            onChange={e => onUpdateStep({ subject: e.target.value })}
            placeholder="z. B. Kurzes Angebot für {{firma}}"
          />
          <EmailComposerToolbar
            section="subject"
            htmlMode={false}
            signatureEnabled={false}
            showSignatureToggle={false}
            onToggleHtml={() => {}}
            onInsertPlaceholder={insertSubjectPlaceholder}
          />
        </div>

        <KeynoteHint variant="warning" storageKey="sequence-anrede-hint" title="Anrede" className="mb-2">
          In Block 1 (Anrede) über <strong>Snippets</strong> {'{{anrede_komma}}'} an der Cursor-Position einfügen.
        </KeynoteHint>

        <div className="grid gap-5">
          <div className="rounded-2xl border border-slate-800/80 bg-slate-950/40 p-5">
            <SectionLabel
              icon={UserCircle}
              step="Block 1"
              title="Anrede"
              hint="Snippets = Platzhalter — werden an der Cursor-Position eingefügt."
            />
            <EmailSectionEditor
              section="anrede"
              label="Anrede"
              value={sections.anrede}
              onChange={v => setSections({ anrede: v })}
              minHeight="min-h-[72px]"
              htmlMode={!!htmlModes[htmlKey('anrede')]}
              onToggleHtml={() => toggleHtml('anrede')}
              signatureEnabled={signatureOn}
              showSignatureToggle={false}
            />
          </div>

          <div className="rounded-2xl border border-brand-500/20 bg-brand-500/[0.04] p-5 sm:p-6">
            <SectionLabel
              icon={MessageSquare}
              step="Block 2"
              title="Ihre Nachricht"
              hint="Eigener Text — Snippets fügen Platzhalter genau dort ein, wo du tippst."
            />
            <EmailSectionEditor
              section="inhalt"
              label="Nachricht"
              value={sections.inhalt}
              onChange={v => setSections({ inhalt: v })}
              minHeight="min-h-[220px] sm:min-h-[260px]"
              placeholder="Ihre Nachricht in eigenen Worten …"
              htmlMode={!!htmlModes[htmlKey('inhalt')]}
              onToggleHtml={() => toggleHtml('inhalt')}
              signatureEnabled={signatureOn}
              showSignatureToggle={false}
            />
          </div>

          <div className="rounded-2xl border border-slate-700/80 bg-slate-900/50 p-5">
            <SectionLabel
              icon={Building2}
              step="Block 3"
              title="Signatur"
              hint="Eigene Signatur tippen; Logo optional per Imgbox links neben dem Text."
            />
            <SignatureImageEditor
              signaturHtml={sections.signatur}
              onSignaturChange={v => setSections({ signatur: v })}
              htmlMode={!!htmlModes[htmlKey('signatur')]}
              onToggleHtml={() => toggleHtml('signatur')}
              signatureEnabled={signatureOn}
              onToggleSignature={toggleSignature}
              onOpenImgbox={openImgboxFlow}
            />
            {selectedWithSignature.length > 0 && (
              <div className="mt-4 pt-4 border-t border-slate-800/60">
                <p className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold mb-2">
                  Gespeicherte Signatur vom Absender
                </p>
                <div className="flex flex-wrap gap-2">
                  {selectedWithSignature.map(s => (
                    <button
                      key={s.id}
                      type="button"
                      className="btn-secondary text-xs"
                      onClick={() => applySenderSignature(s.id)}
                    >
                      {s.signature_label || s.from_name || s.from_email}
                    </button>
                  ))}
                </div>
                <p className="text-[11px] text-slate-500 mt-2">
                  Ersetzt den Signatur-Block in dieser Runde. Unter Outreach → Domains &amp; Accounts
                  pro Account speichern.
                </p>
              </div>
            )}
            {sendersWithSignature.length > 0 && selectedWithSignature.length === 0 && (
              <p className="text-[11px] text-slate-500 mt-3">
                Absender mit gespeicherter Signatur:{' '}
                {sendersWithSignature.map(s => s.from_email).join(', ')} — oben Account ankreuzen, dann hier übernehmen.
              </p>
            )}

            <KeynoteHint
              variant="info"
              storageKey="sequence-imgbox-hint"
              title="Signatur-Bild nur über Imgbox"
              className="mt-4"
            >
              Keine Bilder im E-Mail-Text (Zustellbarkeit). Logo/Foto nur in der Signatur über Toolbar{' '}
              <strong>Imgbox</strong> → HTML-Snippet mit <strong>.png</strong> am Ende der Bild-URL.
            </KeynoteHint>
          </div>
        </div>

        <div className="flex flex-wrap items-end gap-4 pt-2 border-t border-slate-800/60">
          <div>
            <label className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold block mb-1.5">
              Verzögerung nach vorheriger Runde
            </label>
            <div className="flex items-center gap-2">
              <input
                type="number"
                min={0}
                className="input w-28"
                value={currentStep.delay_days ?? 0}
                onChange={e => onUpdateStep({ delay_days: Number(e.target.value) })}
              />
              <span className="text-sm text-slate-500">Tage</span>
            </div>
          </div>
        </div>
      </div>

      <div className="fancy-banner fancy-banner-info">
        <div className="flex items-start gap-3 min-w-0">
          <Clock className="w-5 h-5 text-brand-400 shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold text-sm text-slate-100">Sendefenster &amp; Limits</p>
            <p className="text-xs text-slate-500 mt-0.5">Mails nur in diesem Zeitfenster (Europe/Berlin).</p>
          </div>
        </div>
        <div className="flex flex-wrap items-end gap-4 w-full sm:w-auto">
          <div>
            <label className="text-[10px] text-slate-500 uppercase">Von</label>
            <input type="time" className="input w-[7.5rem] mt-1" value={windowStart} onChange={e => onWindowStart(e.target.value)} />
          </div>
          <div>
            <label className="text-[10px] text-slate-500 uppercase">Bis</label>
            <input type="time" className="input w-[7.5rem] mt-1" value={windowEnd} onChange={e => onWindowEnd(e.target.value)} />
          </div>
          <div>
            <label className="text-[10px] text-slate-500 uppercase">Max / Tag</label>
            <input type="number" className="input w-24 mt-1" value={maxPerDay} onChange={e => onMaxPerDay(Number(e.target.value))} />
          </div>
        </div>
      </div>

      <div className="fancy-card p-4 sm:p-5">
        <p className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold mb-3">Absender-Accounts</p>
        <div className="flex flex-wrap gap-3">
          {senders.map(s => (
            <label
              key={s.id}
              className={`flex items-center gap-2 text-xs cursor-pointer px-3 py-2 rounded-xl border transition-colors ${
                selectedSenderIds.includes(s.id)
                  ? 'border-brand-500/50 bg-brand-500/10 text-brand-200'
                  : 'border-slate-800 text-slate-400 hover:border-slate-600'
              }`}
            >
              <input
                type="checkbox"
                className="rounded border-slate-600"
                checked={selectedSenderIds.includes(s.id)}
                onChange={e => {
                  onSenderIdsChange(
                    e.target.checked
                      ? [...selectedSenderIds, s.id]
                      : selectedSenderIds.filter(x => x !== s.id),
                  )
                }}
              />
              {s.from_email}
            </label>
          ))}
          {senders.length === 0 && (
            <button type="button" className="text-xs text-brand-400 hover:underline" onClick={onOpenSenders}>
              + Absender anlegen
            </button>
          )}
        </div>
      </div>

      <div className="fancy-card p-6 sm:p-8 space-y-5 border-slate-700/50">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="keynote-kicker mb-1">
              <Eye className="w-4 h-4" />
              Live-Vorschau
            </div>
            <p className="text-sm text-slate-500">
              So sieht der Lead die Mail — nutzt die Empfänger oben oder die Suche.
            </p>
          </div>
          <div className="flex flex-col sm:items-end gap-2 w-full sm:w-auto">
            {previewRecipients.length > 0 && (
              <select
                className="input text-sm w-full sm:w-72"
                value={previewLead?.id ?? ''}
                onChange={e => onPreviewLeadChange(Number(e.target.value))}
              >
                {previewRecipients.map(l => (
                  <option key={l.id} value={l.id}>
                    {previewLeadLabel(l)}
                  </option>
                ))}
              </select>
            )}
            <input
              className="input text-sm w-full sm:w-72"
              placeholder="Oder anderen Lead suchen…"
              value={leadSearch}
              onChange={e => onLeadSearch(e.target.value)}
            />
          </div>
        </div>
        {previewLead && (
          <p className="text-xs text-slate-400">
            Vorschau für: <span className="text-slate-300 font-medium">{previewLeadLabel(previewLead)}</span>
          </p>
        )}
        {salutationBadge && (
          <div className="p-3 rounded-xl bg-slate-900/80 border border-slate-800/80 inline-block">{salutationBadge}</div>
        )}
        {preview ? (
          <div className="space-y-4">
            <div className="rounded-xl border border-slate-800 bg-slate-950/60 px-5 py-4">
              <p className="text-[10px] uppercase tracking-widest text-slate-500 mb-1">Betreff</p>
              <p className="text-lg font-semibold text-white">{preview.subject}</p>
            </div>
            <div
              className="prose prose-invert prose-sm sm:prose-base max-w-none p-6 sm:p-8 min-h-[320px] bg-slate-950/50 rounded-2xl border border-slate-800/80"
              dangerouslySetInnerHTML={{ __html: preview.body_html }}
            />
          </div>
        ) : (
          <div className="rounded-2xl border border-dashed border-slate-800 p-12 text-center text-slate-500 text-sm space-y-2">
            {previewError ? (
              <p className="text-amber-400/90">{previewError}</p>
            ) : !previewLead ? (
              <p>Oben mindestens einen <strong className="text-slate-400">Empfänger</strong> hinzufügen oder hier einen Lead suchen.</p>
            ) : !(currentStep.subject || '').trim() ? (
              <p>Betreff für <strong className="text-slate-400">Runde {currentStep.step_order}</strong> eintragen — dann erscheint die Vorschau.</p>
            ) : (
              <p>Vorschau wird geladen…</p>
            )}
          </div>
        )}
      </div>

      <ImgboxGuideModal
        open={guideOpen}
        onClose={() => setGuideOpen(false)}
        onPasteUrl={() => setPasteOpen(true)}
      />
      <ImgboxPasteModal
        open={pasteOpen}
        title="Imgbox HTML-Snippet"
        onClose={() => setPasteOpen(false)}
        onConfirm={insertImageUrl}
      />
    </div>
  )
}
