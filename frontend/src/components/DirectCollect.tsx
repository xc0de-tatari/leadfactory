import { useState } from 'react'
import { Globe, Rocket, Upload } from 'lucide-react'

interface DirectCollectProps {
  loading: boolean
  onScanDomains: (domains: string[], tags: string[]) => Promise<void>
  onImportCsv: (e: React.ChangeEvent<HTMLInputElement>, sourceType: string) => void
}

function parseDomains(text: string): string[] {
  const lines = text.split(/[\n,;]+/).map(l => l.trim()).filter(Boolean)
  const seen = new Set<string>()
  const out: string[] = []
  for (const line of lines) {
    let d = line.replace(/^https?:\/\//i, '').replace(/^www\./i, '').split('/')[0].toLowerCase()
    if (!d || seen.has(d)) continue
    seen.add(d)
    out.push(d)
  }
  return out
}

export default function DirectCollect({ loading, onScanDomains, onImportCsv }: DirectCollectProps) {
  const [domainsText, setDomainsText] = useState('')
  const [tag, setTag] = useState('')

  const domains = parseDomains(domainsText)
  const tags = tag.trim() ? [tag.trim()] : []

  return (
    <div className="flex flex-col items-center justify-center py-8 min-h-[calc(100vh-16rem)]">
    <div className="fancy-card p-6 md:p-8 max-w-2xl w-full mx-auto space-y-6 relative z-[1]">
      <div>
        <div className="keynote-kicker mb-2">
          <Globe className="w-4 h-4" />
          Direct Leads
        </div>
        <h3 className="text-xl font-bold">Domains → Impressum-Daten</h3>
        <p className="text-sm text-slate-500 mt-2">
          Ohne Google Maps: Websites direkt scannen (E-Mail, GF, Telefon).
        </p>
      </div>

      <div>
        <label className="text-xs text-slate-400 uppercase tracking-wider mb-2 block">
          Domains (eine pro Zeile)
        </label>
        <textarea
          className="input min-h-[140px] font-mono text-sm"
          placeholder={'beispiel-gmbh.de\nandere-firma.com'}
          value={domainsText}
          onChange={e => setDomainsText(e.target.value)}
        />
        <p className="text-xs text-slate-500 mt-1">{domains.length} Domain(s) erkannt</p>
      </div>

      <div>
        <label className="text-xs text-slate-400 uppercase tracking-wider mb-2 block">Kampagnen-Tag (optional)</label>
        <input className="input" value={tag} onChange={e => setTag(e.target.value)} placeholder="z.B. direct-q2" />
      </div>

      <button
        type="button"
        disabled={loading || domains.length === 0}
        onClick={() => onScanDomains(domains, tags)}
        className="btn-primary w-full flex items-center justify-center gap-2"
      >
        <Rocket className="w-4 h-4" />
        {loading ? 'Startet…' : `Impressum-Scan starten (${domains.length})`}
      </button>

      <div className="pt-4 border-t border-slate-800/80 flex flex-wrap gap-3">
        <label className="btn-secondary text-sm cursor-pointer flex items-center gap-2">
          <Upload className="w-4 h-4" /> CSV / LinkedIn
          <input type="file" accept=".csv" className="hidden" onChange={e => onImportCsv(e, 'csv_import')} />
        </label>
        <label className="btn-secondary text-sm cursor-pointer flex items-center gap-2">
          <Upload className="w-4 h-4" /> LinkedIn Export
          <input type="file" accept=".csv" className="hidden" onChange={e => onImportCsv(e, 'linkedin_export')} />
        </label>
      </div>
    </div>
    </div>
  )
}
