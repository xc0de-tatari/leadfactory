import { useEffect, useMemo, useState } from 'react'
import { Trash2, ZoomIn, ZoomOut } from 'lucide-react'
import {
  applySignatureImage,
  buildSignatureStorage,
  clampSize,
  expandSignatureHtml,
  parseSignatureHtml,
  removeSignatureImage,
  saveSignatureImagePrefs,
  SIG_SIZE_DEFAULT,
  SIG_SIZE_MAX,
  SIG_SIZE_MIN,
  updateSignatureImageSize,
  type ParsedSignature,
} from '../../lib/campaignSignature'
import { composeTextToHtml, htmlToComposeText } from '../../lib/emailComposerText'
import EmailComposerToolbar from './EmailComposerToolbar'
import { useComposeTextField } from './useComposeTextField'
import { useFieldCursorInsert } from './useFieldCursorInsert'

type Props = {
  signaturHtml: string
  onSignaturChange: (html: string) => void
  htmlMode: boolean
  onToggleHtml: () => void
  signatureEnabled: boolean
  onToggleSignature: () => void
  onOpenImgbox: () => void
}

export default function SignatureImageEditor({
  signaturHtml,
  onSignaturChange,
  htmlMode,
  onToggleHtml,
  signatureEnabled,
  onToggleSignature,
  onOpenImgbox,
}: Props) {
  const parsed = useMemo(() => parseSignatureHtml(signaturHtml), [signaturHtml])
  const [sizeDraft, setSizeDraft] = useState(parsed.image?.sizePx ?? SIG_SIZE_DEFAULT)

  useEffect(() => {
    setSizeDraft(parsed.image?.sizePx ?? SIG_SIZE_DEFAULT)
  }, [parsed.image?.sizePx, parsed.image?.url])

  const displayParsed: ParsedSignature = useMemo(() => {
    if (!parsed.image) return parsed
    return {
      ...parsed,
      image: { ...parsed.image, sizePx: clampSize(sizeDraft) },
    }
  }, [parsed, sizeDraft])

  const composeText = useMemo(
    () => htmlToComposeText(displayParsed.textHtml),
    [displayParsed.textHtml],
  )

  const sigField = useComposeTextField(
    composeText,
    plain => onSignaturChange(buildSignatureStorage(parsed.image, composeTextToHtml(plain))),
    { htmlMode },
  )
  const htmlCursor = useFieldCursorInsert<HTMLTextAreaElement>()

  const insertPlaceholder = (key: string) => {
    if (htmlMode) {
      htmlCursor.insertPlaceholder(signaturHtml, key, onSignaturChange)
      return
    }
    sigField.insertPlaceholder(key)
  }

  const liveTextHtml = useMemo(() => {
    if (htmlMode) return displayParsed.textHtml
    return composeTextToHtml(sigField.display)
  }, [htmlMode, displayParsed.textHtml, sigField.display])

  const previewHtml = useMemo(
    () => expandSignatureHtml(buildSignatureStorage(displayParsed.image, liveTextHtml)),
    [displayParsed.image, liveTextHtml],
  )

  const applySize = (px: number) => {
    const next = clampSize(px)
    setSizeDraft(next)
    if (parsed.image) {
      onSignaturChange(updateSignatureImageSize(signaturHtml, next))
      saveSignatureImagePrefs({ url: parsed.image.url, sizePx: next })
    }
  }

  const removeImage = () => {
    setSizeDraft(SIG_SIZE_DEFAULT)
    onSignaturChange(removeSignatureImage(signaturHtml))
    saveSignatureImagePrefs(null)
  }

  return (
    <div className="email-section-editor rounded-2xl border border-slate-800/80 bg-slate-950/40 overflow-visible focus-within:border-brand-500/25 transition-colors">
      <div className="px-3 py-2 border-b border-slate-800/60 flex items-center justify-between gap-2">
        <span className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">
          Signatur
        </span>
        {parsed.image && !htmlMode && (
          <span className="text-[10px] text-brand-400/80">Vorschau aktiv</span>
        )}
      </div>

      {!htmlMode && (
        <div className="p-4 border-b border-slate-800/50 bg-white/[0.03]">
          <p className="text-[10px] uppercase tracking-widest text-slate-500 mb-3 font-semibold">
            So sieht es in der E-Mail aus
          </p>
          <div
            className="rounded-xl border border-slate-700/60 bg-white p-4 min-h-[88px]"
            style={{ fontFamily: 'Arial, Helvetica, sans-serif' }}
          >
            <div
              className="text-sm text-slate-700 [&_p]:my-0.5 [&_strong]:text-slate-900"
              dangerouslySetInnerHTML={{ __html: previewHtml }}
            />
          </div>
          {!parsed.image && (
            <p className="text-xs text-slate-500 mt-3 text-center py-2">
              Logo/Foto links: Toolbar → <strong className="text-slate-400">Imgbox</strong> → Link einfügen
            </p>
          )}
        </div>
      )}

      {parsed.image && !htmlMode && (
        <div className="px-4 py-3 border-b border-slate-800/50 space-y-2">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">
              Bildgröße
            </span>
            <button
              type="button"
              onClick={removeImage}
              className="text-[10px] text-red-400/90 hover:text-red-300 flex items-center gap-1"
            >
              <Trash2 className="w-3 h-3" />
              Bild entfernen
            </button>
          </div>
          <div className="flex items-center gap-3">
            <ZoomOut className="w-3.5 h-3.5 text-slate-500 shrink-0" />
            <input
              type="range"
              min={SIG_SIZE_MIN}
              max={SIG_SIZE_MAX}
              value={sizeDraft}
              onChange={e => applySize(Number(e.target.value))}
              className="flex-1 accent-brand-500"
            />
            <ZoomIn className="w-3.5 h-3.5 text-slate-500 shrink-0" />
            <span className="text-xs text-slate-400 tabular-nums w-10 text-right">{sizeDraft}px</span>
          </div>
          <p className="text-[10px] text-slate-600">
            Empfohlen: 64–80 px — professionell neben der Signatur, ohne Bounce-Risiko durch große Bilder.
          </p>
        </div>
      )}

      {htmlMode ? (
        <textarea
          {...htmlCursor.bindCursor}
          className="w-full bg-transparent border-0 px-4 py-3 font-mono text-sm leading-relaxed text-slate-100 min-h-[140px] resize-y focus:ring-0 focus:outline-none"
          value={signaturHtml}
          onChange={e => onSignaturChange(e.target.value)}
          spellCheck={false}
        />
      ) : (
        <textarea
          ref={sigField.textareaRef}
          className="w-full bg-transparent border-0 px-4 py-3 text-sm leading-relaxed text-slate-100 min-h-[100px] resize-y focus:ring-0 focus:outline-none"
          value={sigField.display}
          onFocus={sigField.onFocus}
          onBlur={sigField.onBlur}
          onChange={e => sigField.onChange(e.target.value)}
          onSelect={sigField.syncSelection}
          onKeyUp={sigField.syncSelection}
          onClick={sigField.syncSelection}
          placeholder={'Mit freundlichen Grüßen\nMax Mustermann\nFirma · Stadt'}
          spellCheck
        />
      )}

      <EmailComposerToolbar
        section="signatur"
        htmlMode={htmlMode}
        signatureEnabled={signatureEnabled}
        showSignatureToggle
        onToggleHtml={onToggleHtml}
        onToggleSignature={onToggleSignature}
        onInsertPlaceholder={insertPlaceholder}
        onOpenImgbox={onOpenImgbox}
      />
    </div>
  )
}

/** Nach imgbox-URL: Signatur mit Bild neu aufbauen */
export function mergeImgboxIntoSignature(currentSignatur: string, url: string, sizePx?: number) {
  const p = parseSignatureHtml(currentSignatur)
  return applySignatureImage(url, p.textHtml, sizePx ?? p.image?.sizePx ?? SIG_SIZE_DEFAULT)
}
