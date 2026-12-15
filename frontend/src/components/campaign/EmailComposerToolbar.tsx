import {
  useCallback, useEffect, useLayoutEffect, useRef, useState,
} from 'react'
import { createPortal } from 'react-dom'
import {
  Code2, ImagePlus, PenLine, Variable, ChevronDown,
} from 'lucide-react'
import {
  placeholdersForBlock,
  placeholderToken,
  type ComposerBlock,
} from '../../lib/composerPlaceholders'

type Props = {
  section: ComposerBlock
  htmlMode: boolean
  signatureEnabled: boolean
  showSignatureToggle: boolean
  onToggleHtml: () => void
  onToggleSignature?: () => void
  onInsertPlaceholder: (key: string) => void
  /** Nur Signatur: einziger Bild-Weg über imgbox */
  onOpenImgbox?: () => void
}

type MenuPlacement = {
  left: number
  top: number
  maxHeight: number
  openAbove: boolean
}

const MENU_WIDTH = 288
const MENU_GAP = 8

export default function EmailComposerToolbar({
  section,
  htmlMode,
  signatureEnabled,
  showSignatureToggle,
  onToggleHtml,
  onToggleSignature,
  onInsertPlaceholder,
  onOpenImgbox,
}: Props) {
  const [menuOpen, setMenuOpen] = useState(false)
  const [menuPlacement, setMenuPlacement] = useState<MenuPlacement | null>(null)
  const menuBtnRef = useRef<HTMLButtonElement>(null)
  const list = placeholdersForBlock(section)

  const btn =
    'composer-toolbar-btn flex items-center justify-center gap-1.5 px-2.5 py-2 rounded-lg text-[11px] font-medium text-slate-400 hover:text-slate-100 hover:bg-slate-800/80 border border-transparent hover:border-slate-700/80 transition-all shrink-0'

  const updateMenuPlacement = useCallback(() => {
    const el = menuBtnRef.current
    if (!el) return
    const r = el.getBoundingClientRect()
    const spaceAbove = r.top - MENU_GAP
    const spaceBelow = window.innerHeight - r.bottom - MENU_GAP
    const preferredMax = Math.min(256, window.innerHeight - MENU_GAP * 2)
    const openAbove = spaceAbove >= spaceBelow && spaceAbove > 120
    const maxHeight = Math.max(
      120,
      Math.min(preferredMax, openAbove ? spaceAbove : spaceBelow),
    )
    setMenuPlacement({
      left: Math.min(Math.max(MENU_GAP, r.left), window.innerWidth - MENU_WIDTH - MENU_GAP),
      top: openAbove ? r.top - MENU_GAP : r.bottom + MENU_GAP,
      maxHeight,
      openAbove,
    })
  }, [])

  useLayoutEffect(() => {
    if (!menuOpen) {
      setMenuPlacement(null)
      return
    }
    updateMenuPlacement()
    window.addEventListener('resize', updateMenuPlacement)
    window.addEventListener('scroll', updateMenuPlacement, true)
    return () => {
      window.removeEventListener('resize', updateMenuPlacement)
      window.removeEventListener('scroll', updateMenuPlacement, true)
    }
  }, [menuOpen, updateMenuPlacement])

  useEffect(() => {
    if (!menuOpen) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setMenuOpen(false)
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [menuOpen])

  const placeholderMenu = menuOpen && menuPlacement && list.length > 0
    ? createPortal(
        <>
          <div
            className="fixed inset-0 z-[200]"
            aria-hidden
            onClick={() => setMenuOpen(false)}
          />
          <div
            role="listbox"
            className="fixed z-[201] rounded-xl border border-slate-600/90 bg-slate-950 shadow-2xl shadow-black/60 p-1.5 overflow-y-auto"
            style={{
              left: menuPlacement.left,
              top: menuPlacement.top,
              width: MENU_WIDTH,
              maxHeight: menuPlacement.maxHeight,
              transform: menuPlacement.openAbove ? 'translateY(-100%)' : undefined,
            }}
          >
            <p className="text-[10px] uppercase tracking-widest text-slate-500 px-2 py-1.5 font-semibold sticky top-0 bg-slate-950">
              Platzhalter einfügen
            </p>
            {list.map(p => (
              <button
                key={p.key}
                type="button"
                role="option"
                className="w-full text-left px-2.5 py-2 rounded-lg hover:bg-brand-500/10 transition-colors"
                onClick={() => {
                  onInsertPlaceholder(p.key)
                  setMenuOpen(false)
                }}
              >
                <span className="text-xs font-medium text-brand-200 flex items-center gap-1.5 font-mono">
                  <Variable className="w-3 h-3 text-brand-400 shrink-0" />
                  {placeholderToken(p.key)}
                </span>
                <span className="text-[10px] text-slate-500 block mt-0.5 leading-snug">
                  {p.label}
                  {p.hint ? ` — ${p.hint}` : ''}
                </span>
              </button>
            ))}
          </div>
        </>,
        document.body,
      )
    : null

  return (
    <div className="email-composer-toolbar">
      <div className="flex items-center gap-0.5 overflow-x-auto scrollbar-thin py-0.5">
        {showSignatureToggle && onToggleSignature && (
          <button
            type="button"
            className={`${btn} ${signatureEnabled ? 'text-brand-300 border-brand-500/30 bg-brand-500/10' : ''}`}
            onClick={onToggleSignature}
            title="Signatur ein-/ausblenden"
          >
            <PenLine className="w-3.5 h-3.5" />
            Signatur
          </button>
        )}

        {section === 'signatur' && onOpenImgbox && (
          <button
            type="button"
            className={`${btn} text-brand-300/90 border-brand-500/20 hover:border-brand-500/40`}
            onClick={onOpenImgbox}
            title="Logo/Foto nur über imgbox.com (empfohlen für Zustellbarkeit)"
          >
            <ImagePlus className="w-3.5 h-3.5" />
            Imgbox
          </button>
        )}

        {list.length > 0 && (
          <button
            ref={menuBtnRef}
            type="button"
            className={`${btn} ${menuOpen ? 'text-brand-300 border-brand-500/30 bg-brand-500/10' : ''}`}
            onClick={() => setMenuOpen(v => !v)}
            title="Platzhalter an Cursor-Position"
            aria-expanded={menuOpen}
            aria-haspopup="listbox"
          >
            <Variable className="w-3.5 h-3.5" />
            Snippets
            <ChevronDown className={`w-3 h-3 opacity-60 transition-transform ${menuOpen ? 'rotate-180' : ''}`} />
          </button>
        )}

        {section !== 'subject' && (
          <button
            type="button"
            className={`${btn} ${htmlMode ? 'text-brand-300 border-brand-500/30 bg-brand-500/10' : ''}`}
            onClick={onToggleHtml}
            title="HTML-Ansicht"
          >
            <Code2 className="w-3.5 h-3.5" />
            HTML
          </button>
        )}
      </div>
      {placeholderMenu}
    </div>
  )
}
