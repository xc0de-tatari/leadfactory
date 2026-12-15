import { useCallback, useRef, type RefObject } from 'react'
import { placeholderToken } from '../../lib/composerPlaceholders'

type TextElement = HTMLTextAreaElement | HTMLInputElement

export function useFieldCursorInsert<T extends TextElement>() {
  const ref = useRef<T | null>(null)
  const selectionRef = useRef({ start: 0, end: 0 })

  const syncSelection = useCallback(() => {
    const el = ref.current
    if (!el) return
    selectionRef.current = {
      start: el.selectionStart ?? 0,
      end: el.selectionEnd ?? 0,
    }
  }, [])

  const insertAtCursor = useCallback(
    (currentText: string, insertText: string, onResult: (next: string) => void) => {
      const el = ref.current
      let { start, end } = selectionRef.current
      if (el && document.activeElement === el) {
        start = el.selectionStart ?? start
        end = el.selectionEnd ?? end
      }
      const next = currentText.slice(0, start) + insertText + currentText.slice(end)
      const pos = start + insertText.length
      onResult(next)
      requestAnimationFrame(() => {
        if (!el) return
        el.focus()
        el.setSelectionRange(pos, pos)
        selectionRef.current = { start: pos, end: pos }
      })
    },
    [],
  )

  const insertPlaceholder = useCallback(
    (currentText: string, key: string, onResult: (next: string) => void) => {
      insertAtCursor(currentText, placeholderToken(key), onResult)
    },
    [insertAtCursor],
  )

  const bindCursor = {
    ref: ref as RefObject<T>,
    onSelect: syncSelection,
    onKeyUp: syncSelection,
    onClick: syncSelection,
    onFocus: syncSelection,
    onBlur: syncSelection,
  }

  return { ref, syncSelection, insertAtCursor, insertPlaceholder, bindCursor }
}
