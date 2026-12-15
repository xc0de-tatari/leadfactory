import { ExternalLink, X } from 'lucide-react'
import { IMGBOX_UPLOAD_URL } from '../../lib/imgbox'

type Props = {
  open: boolean
  onClose: () => void
  onPasteUrl: () => void
}

const STEPS = [
  {
    title: 'imgbox.com öffnen',
    body: '„UPLOAD IMAGES“ → dein Logo oder Profilfoto wählen.',
    link: IMGBOX_UPLOAD_URL,
  },
  {
    title: 'Einstellungen',
    body: 'Thumbnail: Full size (nicht „Links only“). Dann „Start upload“.',
  },
  {
    title: 'HTML-Snippet kopieren',
    body: 'Nur unter „HTML-Code“ den kompletten HTML-Snippet kopieren — nicht den Direct Link.',
    example: '<img src="https://thumbs2.imgbox.com/…/logo.png" />',
  },
  {
    title: 'Wichtig: .png am Ende',
    body: 'Die Bild-URL im src="…" muss mit .png enden. Fehlt die Endung, .png vor dem schließenden Anführungszeichen ergänzen — sonst funktioniert es nicht.',
    example: '…/mein-logo.png',
  },
  {
    title: 'In LeadFactory',
    body: '„HTML-Snippet einfügen“ — Logo erscheint links neben der Signatur (Größe danach einstellbar).',
  },
]

export default function ImgboxGuideModal({ open, onClose, onPasteUrl }: Props) {
  if (!open) return null

  return (
    <div
      className="fixed inset-0 z-[108] flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm"
      onClick={onClose}
    >
      <div className="fancy-modal fancy-fade-in w-full max-w-md" onClick={e => e.stopPropagation()}>
        <div className="flex items-start justify-between gap-3 mb-4">
          <div>
            <p className="text-[10px] uppercase tracking-widest text-brand-400 font-semibold">imgbox.com</p>
            <h3 className="text-lg font-bold text-white mt-1">Logo in der Signatur</h3>
            <p className="text-xs text-slate-500 mt-1">
              Einziger Weg für Bilder — keine Uploads im E-Mail-Text (bessere Zustellbarkeit).
            </p>
          </div>
          <button type="button" onClick={onClose} className="p-2 rounded-xl hover:bg-slate-800 text-slate-400">
            <X className="w-5 h-5" />
          </button>
        </div>

        <ol className="space-y-2.5">
          {STEPS.map((s, i) => (
            <li
              key={s.title}
              className="flex gap-3 rounded-xl border border-slate-800/80 bg-slate-950/50 px-3 py-2.5"
            >
              <span className="w-7 h-7 rounded-lg bg-brand-500/20 text-brand-300 text-xs font-bold flex items-center justify-center shrink-0">
                {i + 1}
              </span>
              <div className="min-w-0">
                <p className="text-sm font-medium text-slate-200">{s.title}</p>
                <p className="text-xs text-slate-500 mt-0.5 leading-relaxed">{s.body}</p>
                {'example' in s && s.example && (
                  <code className="block text-[10px] text-slate-600 mt-1.5 font-mono break-all">{s.example}</code>
                )}
                {'link' in s && s.link && (
                  <a
                    href={s.link}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-xs text-brand-400 mt-1.5 hover:underline"
                  >
                    Öffnen
                    <ExternalLink className="w-3 h-3" />
                  </a>
                )}
              </div>
            </li>
          ))}
        </ol>

        <div className="flex flex-wrap gap-2 mt-6 justify-end">
          <a
            href={IMGBOX_UPLOAD_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="btn-secondary text-sm inline-flex items-center gap-1.5"
          >
            <ExternalLink className="w-3.5 h-3.5" />
            Imgbox
          </a>
          <button type="button" className="btn-primary text-sm" onClick={() => { onClose(); onPasteUrl() }}>
            HTML-Snippet einfügen
          </button>
        </div>
      </div>
    </div>
  )
}
