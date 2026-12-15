import { useEffect, useMemo, useRef, useState } from 'react'
import { ChevronDown, Search } from 'lucide-react'
import type { ShopIndustryGroup } from '../../lib/shopApi'

type Props = {
  value: string
  onChange: (value: string) => void
  groups: ShopIndustryGroup[]
  allIndustries: string[]
}

export default function IndustrySelect({ value, onChange, groups, allIndustries }: Props) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const rootRef = useRef<HTMLDivElement>(null)
  const searchRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (!open) return
    const onDoc = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setOpen(false)
      }
    }
    document.addEventListener('mousedown', onDoc)
    const t = window.setTimeout(() => searchRef.current?.focus(), 80)
    return () => {
      document.removeEventListener('mousedown', onDoc)
      window.clearTimeout(t)
    }
  }, [open])

  const filteredGroups = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q) return groups
    return groups
      .map(g => ({
        ...g,
        industries: g.industries.filter((i: string) => i.toLowerCase().includes(q)),
      }))
      .filter(g => g.industries.length > 0)
  }, [groups, query])

  const flatFiltered = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q) return []
    return allIndustries.filter(i => i.toLowerCase().includes(q)).slice(0, 12)
  }, [allIndustries, query, groups])

  const pick = (name: string) => {
    onChange(name)
    setOpen(false)
    setQuery('')
  }

  return (
    <div className="lp-industry-select" ref={rootRef}>
      <button
        type="button"
        id="shop-industry"
        className={`lp-industry-trigger ${open ? 'lp-industry-trigger--open' : ''}`}
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => setOpen(v => !v)}
      >
        <span className={value ? 'text-slate-100' : 'text-slate-500'}>
          {value || 'Branche wählen…'}
        </span>
        <ChevronDown className={`w-4 h-4 text-slate-500 transition-transform ${open ? 'rotate-180' : ''}`} />
      </button>

      {open && (
        <div className="lp-industry-panel" role="listbox">
          <div className="lp-industry-search-wrap">
            <Search className="w-4 h-4 text-slate-500 shrink-0" />
            <input
              ref={searchRef}
              type="search"
              className="lp-industry-search"
              placeholder="Branche suchen…"
              value={query}
              onChange={e => setQuery(e.target.value)}
              autoComplete="off"
            />
          </div>

          <div className="lp-industry-scroll">
            {query.trim() && flatFiltered.length > 0 && (
              <div className="lp-industry-group">
                <p className="lp-industry-cat">Suchergebnisse</p>
                {flatFiltered.map(name => (
                  <button
                    key={`s-${name}`}
                    type="button"
                    role="option"
                    aria-selected={value === name}
                    className={`lp-industry-option ${value === name ? 'lp-industry-option--active' : ''}`}
                    onClick={() => pick(name)}
                  >
                    {name}
                  </button>
                ))}
              </div>
            )}

            {filteredGroups.map(group => (
              <div key={group.category} className="lp-industry-group">
                <p className="lp-industry-cat">{group.category}</p>
                {group.industries.map((name: string) => (
                  <button
                    key={name}
                    type="button"
                    role="option"
                    aria-selected={value === name}
                    className={`lp-industry-option ${value === name ? 'lp-industry-option--active' : ''}`}
                    onClick={() => pick(name)}
                  >
                    {name}
                  </button>
                ))}
              </div>
            ))}

            {filteredGroups.length === 0 && (
              <p className="lp-industry-empty">Keine Branche gefunden.</p>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
