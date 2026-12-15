import { useCallback, useEffect, useRef, useState } from 'react'
import { composeTextToHtml } from '../../lib/emailComposerText'
import { placeholderToken } from '../../lib/composerPlaceholders'

/**
 * Lokaler Text während der Eingabe — verhindert Cursor-Sprünge und kaputtes Undo,
 * wenn der Parent bei jedem Tastendruck HTML neu speichert.
 */
export function useComposeTextField(
  composeText: string,
  onHtmlChange: (html: string) => void,
  options?: { htmlMode?: boolean },
) {
  const [draft, setDraft] = useState<string | null>(null)
  const focusedRef = useRef(false)
  const textareaRef = useRef<HTMLTextAreaElement | null>(null)
  const selectionRef = useRef({ start: 0, end: 0 })
  const htmlMode = options?.htmlMode ?? false

  useEffect(() => {
    if (htmlMode) {
      focusedRef.current = false
      setDraft(null)
      return
    }
    if (!focusedRef.current) setDraft(null)
    else setDraft(composeText)
  }, [composeText, htmlMode])

  const display = draft ?? composeText

  const syncSelection = useCallback(() => {
    const el = textareaRef.current
    if (!el) return
    selectionRef.current = {
      start: el.selectionStart ?? 0,
      end: el.selectionEnd ?? 0,
    }
  }, [])

  const onFocus = () => {
    focusedRef.current = true
    setDraft(composeText)
    syncSelection()
  }

  const onBlur = () => {
    syncSelection()
    focusedRef.current = false
    setDraft(null)
  }

  const onChange = (plain: string) => {
    setDraft(plain)
    onHtmlChange(composeTextToHtml(plain))
  }

  const insertPlaceholder = useCallback(
    (key: string) => {
      const token = placeholderToken(key)
      const current = draft ?? composeText
      const el = textareaRef.current
      let { start, end } = selectionRef.current
      if (el && document.activeElement === el) {
        start = el.selectionStart ?? start
        end = el.selectionEnd ?? end
      }
      const next = current.slice(0, start) + token + current.slice(end)
      const pos = start + token.length
      setDraft(next)
      onHtmlChange(composeTextToHtml(next))
      requestAnimationFrame(() => {
        if (!el) return
        el.focus()
        el.setSelectionRange(pos, pos)
        selectionRef.current = { start: pos, end: pos }
      })
    },
    [composeText, draft, onHtmlChange],
  )

  return {
    display,
    textareaRef,
    onFocus,
    onBlur,
    onChange,
    syncSelection,
    insertPlaceholder,
  }
}
