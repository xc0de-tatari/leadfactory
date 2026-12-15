import { useCallback, useEffect, useRef, useState } from 'react'
import { Check, Upload, X, ZoomIn, ZoomOut } from 'lucide-react'

type Props = {
  open: boolean
  onClose: () => void
  onCropped: (blob: Blob) => void | Promise<void>
}

const VIEW = 220
const OUTPUT = 256

function exportRoundAvatar(
  img: HTMLImageElement,
  scale: number,
  panX: number,
  panY: number,
): Promise<Blob> {
  const canvas = document.createElement('canvas')
  canvas.width = OUTPUT
  canvas.height = OUTPUT
  const ctx = canvas.getContext('2d')
  if (!ctx) return Promise.reject(new Error('Canvas nicht verfügbar'))

  ctx.beginPath()
  ctx.arc(OUTPUT / 2, OUTPUT / 2, OUTPUT / 2, 0, Math.PI * 2)
  ctx.closePath()
  ctx.clip()

  const base = Math.max(img.width, img.height)
  const drawSize = base * scale
  const cx = OUTPUT / 2 + panX
  const cy = OUTPUT / 2 + panY
  ctx.drawImage(img, cx - drawSize / 2, cy - drawSize / 2, drawSize, drawSize)

  return new Promise((resolve, reject) => {
    canvas.toBlob(
      b => (b ? resolve(b) : reject(new Error('Export fehlgeschlagen'))),
      'image/jpeg',
      0.92,
    )
  })
}

export default function AvatarCropModal({ open, onClose, onCropped }: Props) {
  const [src, setSrc] = useState<string | null>(null)
  const [scale, setScale] = useState(1.2)
  const [pan, setPan] = useState({ x: 0, y: 0 })
  const [busy, setBusy] = useState(false)
  const [dragging, setDragging] = useState(false)
  const dragStart = useRef({ x: 0, y: 0, panX: 0, panY: 0 })
  const imgRef = useRef<HTMLImageElement | null>(null)
  const fileRef = useRef<HTMLInputElement>(null)

  const reset = useCallback(() => {
    setSrc(null)
    setScale(1.2)
    setPan({ x: 0, y: 0 })
  }, [])

  useEffect(() => {
    if (!open) reset()
  }, [open, reset])

  const onFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    if (!file.type.startsWith('image/')) return
    const url = URL.createObjectURL(file)
    setSrc(prev => {
      if (prev) URL.revokeObjectURL(prev)
      return url
    })
    setScale(1.2)
    setPan({ x: 0, y: 0 })
    e.target.value = ''
  }

  const apply = async () => {
    if (!imgRef.current || !src) return
    setBusy(true)
    try {
      const blob = await exportRoundAvatar(imgRef.current, scale, pan.x, pan.y)
      await onCropped(blob)
      onClose()
    } finally {
      setBusy(false)
    }
  }

  if (!open) return null

  return (
    <div
      className="fixed inset-0 z-[110] flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="fancy-modal w-full max-w-md"
        onClick={e => e.stopPropagation()}
      >
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-bold text-white">Profilbild zuschneiden</h3>
          <button type="button" onClick={onClose} className="p-2 rounded-xl hover:bg-slate-800 text-slate-400">
            <X className="w-5 h-5" />
          </button>
        </div>

        {!src ? (
          <div className="text-center py-8">
            <button
              type="button"
              className="btn-primary text-sm inline-flex items-center gap-2"
              onClick={() => fileRef.current?.click()}
            >
              <Upload className="w-4 h-4" />
              Bild wählen
            </button>
            <p className="text-xs text-slate-500 mt-3">JPEG, PNG oder WebP · max. 2 MB</p>
          </div>
        ) : (
          <>
            <div
              className="relative mx-auto rounded-full overflow-hidden bg-slate-900 ring-2 ring-brand-500/30 cursor-grab active:cursor-grabbing"
              style={{ width: VIEW, height: VIEW }}
              onPointerDown={e => {
                setDragging(true)
                dragStart.current = { x: e.clientX, y: e.clientY, panX: pan.x, panY: pan.y }
                ;(e.target as HTMLElement).setPointerCapture(e.pointerId)
              }}
              onPointerMove={e => {
                if (!dragging) return
                setPan({
                  x: dragStart.current.panX + (e.clientX - dragStart.current.x),
                  y: dragStart.current.panY + (e.clientY - dragStart.current.y),
                })
              }}
              onPointerUp={e => {
                setDragging(false)
                try {
                  ;(e.target as HTMLElement).releasePointerCapture(e.pointerId)
                } catch {
                  /* ignore */
                }
              }}
              onPointerLeave={() => setDragging(false)}
            >
              <img
                ref={imgRef}
                src={src}
                alt=""
                draggable={false}
                className="absolute left-1/2 top-1/2 max-w-none select-none pointer-events-none"
                style={{
                  transform: `translate(calc(-50% + ${pan.x}px), calc(-50% + ${pan.y}px)) scale(${scale})`,
                  transformOrigin: 'center center',
                }}
                onLoad={() => setScale(1.2)}
              />
            </div>
            <p className="text-xs text-slate-500 text-center mt-2">Ziehen zum Verschieben</p>

            <div className="flex items-center gap-3 mt-5">
              <ZoomOut className="w-4 h-4 text-slate-500 shrink-0" />
              <input
                type="range"
                min={0.6}
                max={3}
                step={0.05}
                value={scale}
                onChange={e => setScale(Number(e.target.value))}
                className="flex-1 accent-brand-500"
              />
              <ZoomIn className="w-4 h-4 text-slate-500 shrink-0" />
            </div>

            <div className="flex gap-2 mt-6 justify-end">
              <button type="button" className="btn-secondary text-sm" onClick={() => fileRef.current?.click()}>
                Anderes Bild
              </button>
              <button
                type="button"
                className="btn-primary text-sm flex items-center gap-2"
                disabled={busy}
                onClick={apply}
              >
                <Check className="w-4 h-4" />
                {busy ? 'Speichern…' : 'Übernehmen'}
              </button>
            </div>
          </>
        )}

        <input
          ref={fileRef}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          className="hidden"
          onChange={onFile}
        />
      </div>
    </div>
  )
}
