import { useCallback, useEffect, useRef, useState, type CSSProperties } from 'react'
import { createPortal } from 'react-dom'
import { ChevronDown } from 'lucide-react'

export type FancySelectOption = {
  value: string
  label: string
  hint?: string
}

type Props = {
  value: string
  onChange: (value: string) => void
  options: FancySelectOption[]
  placeholder?: string
  disabled?: boolean
  className?: string
  emptyLabel?: string
}

const MENU_GAP_PX = 8
const MENU_MAX_HEIGHT_PX = 208

export default function FancySelect({
  value,
  onChange,
  options,
  placeholder = 'Auswählen…',
  disabled,
  className = '',
  emptyLabel = 'Keine Einträge',
}: Props) {
  const [open, setOpen] = useState(false)
  const [menuStyle, setMenuStyle] = useState<CSSProperties>({})
  const [openUpward, setOpenUpward] = useState(false)
  const rootRef = useRef<HTMLDivElement>(null)
  const buttonRef = useRef<HTMLButtonElement>(null)
  const menuRef = useRef<HTMLDivElement>(null)

  const selected = options.find(o => o.value === value)

  const updateMenuPosition = useCallback(() => {
    const btn = buttonRef.current
    if (!btn) return
    const rect = btn.getBoundingClientRect()
    const menuHeight = Math.min(
      menuRef.current?.offsetHeight ?? MENU_MAX_HEIGHT_PX,
      MENU_MAX_HEIGHT_PX,
    )
    const spaceBelow = window.innerHeight - rect.bottom
    const spaceAbove = rect.top
    const upward = spaceBelow < menuHeight + MENU_GAP_PX && spaceAbove > spaceBelow
    setOpenUpward(upward)

    setMenuStyle({
      position: 'fixed',
      left: rect.left,
      width: rect.width,
      zIndex: 9999,
      ...(upward
        ? { bottom: window.innerHeight - rect.top + MENU_GAP_PX }
        : { top: rect.top + rect.height + MENU_GAP_PX }),
    })
  }, [])

  useEffect(() => {
    if (!open) return
    updateMenuPosition()
    const onReposition = () => updateMenuPosition()
    window.addEventListener('resize', onReposition)
    window.addEventListener('scroll', onReposition, true)
    return () => {
      window.removeEventListener('resize', onReposition)
      window.removeEventListener('scroll', onReposition, true)
    }
  }, [open, options.length, updateMenuPosition])

  useEffect(() => {
    if (!open) return
    const frame = window.requestAnimationFrame(() => updateMenuPosition())
    return () => window.cancelAnimationFrame(frame)
  }, [open, updateMenuPosition])

  useEffect(() => {
    const onDoc = (e: MouseEvent) => {
      const target = e.target as Node
      if (rootRef.current?.contains(target)) return
      if (menuRef.current?.contains(target)) return
      setOpen(false)
    }
    document.addEventListener('mousedown', onDoc)
    return () => document.removeEventListener('mousedown', onDoc)
  }, [])

  const menu = open && !disabled && (
    <div
      ref={menuRef}
      style={menuStyle}
      className={`rounded-2xl border border-slate-600 bg-slate-950 shadow-2xl shadow-black/60 overflow-hidden ${
        openUpward ? 'origin-bottom' : 'origin-top'
      }`}
      role="listbox"
    >
      <ul className="max-h-52 overflow-y-auto py-1">
        {options.length === 0 ? (
          <li className="px-4 py-3 text-xs text-slate-600">{emptyLabel}</li>
        ) : (
          options.map(opt => {
            const active = opt.value === value
            return (
              <li key={opt.value}>
                <button
                  type="button"
                  role="option"
                  aria-selected={active}
                  className={`w-full text-left px-4 py-2.5 flex items-center justify-between gap-3 transition-colors ${
                    active
                      ? 'bg-brand-500/15 text-brand-100'
                      : 'text-slate-200 hover:bg-slate-800/70'
                  }`}
                  onClick={() => {
                    onChange(opt.value)
                    setOpen(false)
                  }}
                >
                  <span className="text-sm truncate font-medium">{opt.label}</span>
                  {opt.hint && (
                    <span className="text-[10px] text-slate-500 shrink-0 tabular-nums">{opt.hint}</span>
                  )}
                </button>
              </li>
            )
          })
        )}
      </ul>
    </div>
  )

  return (
    <div className={`relative min-w-[140px] ${className}`} ref={rootRef}>
      <button
        ref={buttonRef}
        type="button"
        disabled={disabled}
        onClick={() => !disabled && setOpen(v => !v)}
        className={`w-full flex items-center gap-2 text-left text-xs sm:text-sm px-3 py-2.5 rounded-xl border backdrop-blur-md transition-all ${
          disabled
            ? 'opacity-50 cursor-not-allowed border-slate-800 bg-slate-900/40 text-slate-500'
            : open
              ? 'border-brand-500/50 bg-slate-900/80 text-slate-100 shadow-lg shadow-brand-500/10'
              : 'border-slate-700/80 bg-slate-800/60 text-slate-200 hover:border-slate-600 hover:bg-slate-800/80'
        }`}
      >
        <span className={`flex-1 truncate ${selected ? 'text-slate-100' : 'text-slate-500'}`}>
          {selected ? selected.label : placeholder}
        </span>
        {selected?.hint && (
          <span className="text-[10px] text-slate-500 shrink-0 hidden sm:inline">{selected.hint}</span>
        )}
        <ChevronDown
          className={`w-4 h-4 shrink-0 text-slate-500 transition-transform ${open ? 'rotate-180 text-brand-400' : ''}`}
        />
      </button>

      {menu && createPortal(menu, document.body)}
    </div>
  )
}
