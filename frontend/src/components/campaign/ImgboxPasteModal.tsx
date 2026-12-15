import { useState } from 'react'
import { Check, Link2, X } from 'lucide-react'
import { parseImgboxImageUrl } from '../../lib/imgbox'

type Props = {
  open: boolean
  title: string
  onClose: () => void
  onConfirm: (url: string) => void
}

export default function ImgboxPasteModal({ open, title, onClose, onConfirm }: Props) {
  const [raw, setRaw] = useState('')
  const parsed = parseImgboxImageUrl(raw)
  const showHint = raw.length > 0 && !parsed

  if (!open) return null

  return (
    <div className="fixed inset-0 z-[109] flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm" onClick={onClose}>
      <div className="fancy-modal w-full max-w-md" onClick={e => e.stopPropagation()}>
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-base font-bold text-white flex items-center gap-2">
            <Link2 className="w-4 h-4 text-brand-400" />
            {title}
          </h3>
          <button type="button" onClick={onClose} className="p-2 rounded-xl hover:bg-slate-800 text-slate-400">
            <X className="w-5 h-5" />
          </button>
        </div>
        <p className="text-xs text-slate-500 mb-3 leading-relaxed">
          Nur den <strong className="text-slate-400">HTML-Snippet</strong> von imgbox („HTML-Code“) einfügen —{' '}
          <strong className="text-slate-400">kein</strong> Direct Link. Die{' '}
          <code className="text-brand-300/90">src</code>-URL muss mit{' '}
          <code className="text-brand-300/90">.png</code> enden; falls nicht,{' '}
          <code className="text-brand-300/90">.png</code> vor dem <code className="text-brand-300/90">"</code>{' '}
          ergänzen.
        </p>
        <textarea
          className="input font-mono text-xs min-h-[88px]"
          placeholder='<img src="https://thumbs2.imgbox.com/…/logo.png" />'
          value={raw}
          onChange={e => setRaw(e.target.value)}
        />
        {parsed && (
          <p className="text-[11px] text-emerald-400/90 mt-2 truncate" title={parsed}>
            Erkannt: {parsed}
          </p>
        )}
        {showHint && (
          <p className="text-xs text-amber-400/90 mt-2">
            HTML-Snippet aus imgbox „HTML-Code“ einfügen — die src-URL muss mit .png enden.
          </p>
        )}
        <div className="flex justify-end gap-2 mt-5">
          <button type="button" className="btn-secondary text-sm" onClick={onClose}>
            Abbrechen
          </button>
          <button
            type="button"
            className="btn-primary text-sm flex items-center gap-1.5"
            disabled={!parsed}
            onClick={() => {
              if (parsed) onConfirm(parsed)
              setRaw('')
              onClose()
            }}
          >
            <Check className="w-4 h-4" />
            Einfügen
          </button>
        </div>
      </div>
    </div>
  )
}
