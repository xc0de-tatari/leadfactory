import { useMemo } from 'react'
import EmailComposerToolbar from './EmailComposerToolbar'
import type { EmailBodySections } from '../../lib/emailTemplates'
import { htmlToComposeText } from '../../lib/emailComposerText'
import { useComposeTextField } from './useComposeTextField'
import { useFieldCursorInsert } from './useFieldCursorInsert'

type Props = {
  section: keyof EmailBodySections
  label: string
  value: string
  onChange: (v: string) => void
  minHeight: string
  placeholder?: string
  htmlMode: boolean
  onToggleHtml: () => void
  signatureEnabled: boolean
  showSignatureToggle: boolean
  onToggleSignature?: () => void
}

export default function EmailSectionEditor({
  section,
  label,
  value,
  onChange,
  minHeight,
  placeholder,
  htmlMode,
  onToggleHtml,
  signatureEnabled,
  showSignatureToggle,
  onToggleSignature,
}: Props) {
  const composeText = useMemo(() => htmlToComposeText(value), [value])
  const field = useComposeTextField(composeText, onChange, { htmlMode })
  const htmlCursor = useFieldCursorInsert<HTMLTextAreaElement>()

  const insertPlaceholder = (key: string) => {
    if (htmlMode) {
      htmlCursor.insertPlaceholder(value, key, onChange)
    } else {
      field.insertPlaceholder(key)
    }
  }

  return (
    <div className="email-section-editor rounded-2xl border border-slate-800/80 bg-slate-950/40 overflow-visible focus-within:border-brand-500/25 transition-colors">
      <div className="px-3 py-2 border-b border-slate-800/60 flex items-center justify-between gap-2">
        <span className="text-[10px] uppercase tracking-widest text-slate-500 font-semibold">{label}</span>
        {htmlMode ? (
          <span className="text-[10px] text-brand-400/80 font-mono">HTML</span>
        ) : (
          <span className="text-[10px] text-slate-600">Freier Text · Enter = neue Zeile</span>
        )}
      </div>
      {htmlMode ? (
        <textarea
          {...htmlCursor.bindCursor}
          className={`w-full bg-transparent border-0 px-4 py-3 font-mono text-sm leading-relaxed text-slate-100 placeholder-slate-600 resize-y focus:ring-0 focus:outline-none ${minHeight}`}
          value={value}
          onChange={e => onChange(e.target.value)}
          placeholder={placeholder}
          spellCheck={false}
        />
      ) : (
        <textarea
          ref={field.textareaRef}
          className={`w-full bg-transparent border-0 px-4 py-3 text-sm leading-relaxed text-slate-100 placeholder-slate-600 resize-y focus:ring-0 focus:outline-none ${minHeight}`}
          value={field.display}
          onFocus={field.onFocus}
          onBlur={field.onBlur}
          onChange={e => field.onChange(e.target.value)}
          onSelect={field.syncSelection}
          onKeyUp={field.syncSelection}
          onClick={field.syncSelection}
          placeholder={placeholder ?? 'Eigener Text — Snippets fügen Platzhalter an der Cursor-Position ein'}
          spellCheck
        />
      )}
      <EmailComposerToolbar
        section={section}
        htmlMode={htmlMode}
        signatureEnabled={signatureEnabled}
        showSignatureToggle={showSignatureToggle}
        onToggleHtml={onToggleHtml}
        onToggleSignature={onToggleSignature}
        onInsertPlaceholder={insertPlaceholder}
      />
    </div>
  )
}
