import { useEffect, useMemo, useState } from 'react'
import { Building2, Loader2, Save } from 'lucide-react'
import { api, EmailSender } from '../../lib/api'
import { DEFAULT_SIGNATUR_HTML } from '../../lib/emailTemplates'
import { normalizeSignatureStorage, saveSignatureImagePrefs, SIG_SIZE_DEFAULT } from '../../lib/campaignSignature'
import { notifyApiError, notifySuccess } from '../../lib/notify'
import SignatureImageEditor, { mergeImgboxIntoSignature } from './SignatureImageEditor'
import ImgboxGuideModal from './ImgboxGuideModal'
import ImgboxPasteModal from './ImgboxPasteModal'
type Props = {
  sender: EmailSender
  onSaved: () => void
  onClose?: () => void
  centered?: boolean
}

export default function EmailSenderSignatureSettings({ sender, onSaved, onClose, centered }: Props) {
  const [label, setLabel] = useState(sender.signature_label || 'Standard-Signatur')
  const [signaturHtml, setSignaturHtml] = useState(
    sender.signature_html?.trim() || DEFAULT_SIGNATUR_HTML,
  )
  const [htmlMode, setHtmlMode] = useState(false)
  const [signatureOn, setSignatureOn] = useState(true)
  const [saving, setSaving] = useState(false)
  const [guideOpen, setGuideOpen] = useState(false)
  const [pasteOpen, setPasteOpen] = useState(false)

  useEffect(() => {
    setLabel(sender.signature_label || 'Standard-Signatur')
    setSignaturHtml(sender.signature_html?.trim() || DEFAULT_SIGNATUR_HTML)
    setSignatureOn(true)
  }, [sender.id, sender.signature_html, sender.signature_label])

  const insertImageUrl = (url: string) => {
    setSignaturHtml(prev => mergeImgboxIntoSignature(prev, url))
    saveSignatureImagePrefs({ url, sizePx: SIG_SIZE_DEFAULT })
  }

  const storageHtml = useMemo(
    () => normalizeSignatureStorage(signaturHtml),
    [signaturHtml],
  )

  const save = async () => {
    setSaving(true)
    try {
      await api.updateEmailSender(sender.id, {
        signature_label: label.trim() || 'Standard-Signatur',
        signature_html: signatureOn ? storageHtml : null,
      })
      notifySuccess(`Signatur für ${sender.from_email} gespeichert`)
      onSaved()
      onClose?.()
    } catch (e) {
      notifyApiError(e, 'Signatur speichern')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div
      className={`mt-4 pt-4 border-t border-slate-800/80 space-y-4 ${
        centered ? 'text-center max-w-2xl mx-auto w-full' : ''
      }`}
    >
      <div className={`flex gap-3 ${centered ? 'flex-col items-center' : 'items-start'}`}>
        <Building2 className="w-5 h-5 text-brand-400 shrink-0" />
        <div className={centered ? 'max-w-lg' : ''}>
          <p className="font-semibold text-sm text-slate-100">Signatur-Einstellungen</p>
          <p className="text-xs text-slate-500 mt-0.5">
            Wird am Account <span className="text-slate-400">{sender.from_email}</span> gespeichert —
            in Kampagnen per Klick übernehmbar.
          </p>
        </div>
      </div>

      <div>
        <label className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">
          Bezeichnung (z. B. in der Auswahl)
        </label>
        <input
          className="input text-sm mt-1"
          value={label}
          onChange={e => setLabel(e.target.value)}
          placeholder="Standard-Signatur"
        />
      </div>

      <SignatureImageEditor
        signaturHtml={signaturHtml}
        onSignaturChange={setSignaturHtml}
        htmlMode={htmlMode}
        onToggleHtml={() => setHtmlMode(m => !m)}
        signatureEnabled={signatureOn}
        onToggleSignature={() => setSignatureOn(v => !v)}
        onOpenImgbox={() => setGuideOpen(true)}
      />

      <div className={`flex flex-wrap gap-2 ${centered ? 'justify-center' : ''}`}>
        <button type="button" className="btn-primary text-sm inline-flex items-center gap-2" disabled={saving} onClick={() => void save()}>
          {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
          Signatur speichern
        </button>
        {onClose && (
          <button type="button" className="btn-secondary text-sm" disabled={saving} onClick={onClose}>
            Schließen
          </button>
        )}
      </div>

      <ImgboxGuideModal open={guideOpen} onClose={() => setGuideOpen(false)} onPasteUrl={() => setPasteOpen(true)} />
      <ImgboxPasteModal
        open={pasteOpen}
        title="Logo für Absender-Signatur"
        onClose={() => setPasteOpen(false)}
        onConfirm={insertImageUrl}
      />
    </div>
  )
}
