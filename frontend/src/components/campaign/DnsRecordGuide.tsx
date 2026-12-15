import { Copy } from 'lucide-react'
import type { DnsRecord } from '../../lib/api'
import { notifySuccess } from '../../lib/notify'

function copyText(text: string) {
  void navigator.clipboard.writeText(text).catch(() => {})
}

function recordPurpose(rec: DnsRecord): string {
  const kind = (rec.record || '').toUpperCase()
  if (kind.includes('DKIM')) return 'E-Mail-Signatur (DKIM) — Wert nicht verändern'
  if (kind.includes('SPF') && (rec.type || '').toUpperCase() === 'MX') return 'Versand über Resend (SPF als MX-Record)'
  if (kind.includes('SPF')) return 'Versand erlauben (SPF)'
  if (kind.includes('RECEIVING') || kind === 'MX') return 'Eingehende Mail (MX) — nur bei Bedarf'
  if (kind.includes('TRACKING')) return 'Link-Tracking (optional)'
  return rec.record || 'DNS-Eintrag für Versand'
}

type FieldRowProps = {
  label: string
  godaddyLabel: string
  value?: string | null
  emphasize?: boolean
}

function DnsFieldRow({ label, godaddyLabel, value, emphasize }: FieldRowProps) {
  const v = (value ?? '').trim()
  const empty = !v

  return (
    <div className={`domain-dns-field ${emphasize ? 'domain-dns-field--emphasize' : ''}`}>
      <div className="domain-dns-field-labels">
        <span className="domain-dns-field-label">{label}</span>
        <span className="domain-dns-field-godaddy">In GoDaddy: „{godaddyLabel}“</span>
      </div>
      <div className="domain-dns-field-value-row">
        <code className={`domain-dns-field-value ${empty ? 'domain-dns-field-value--empty' : ''}`}>
          {empty ? '(leer lassen oder Standard)' : v}
        </code>
        <button
          type="button"
          className="domain-dns-copy-btn"
          disabled={empty}
          title={`${label} kopieren`}
          onClick={() => {
            copyText(v)
            notifySuccess(`${label} kopiert — in GoDaddy unter „${godaddyLabel}“ einfügen`)
          }}
        >
          <Copy className="w-3.5 h-3.5" />
          Kopieren
        </button>
      </div>
    </div>
  )
}

function DnsRecordCard({ rec, index, total }: { rec: DnsRecord; index: number; total: number }) {
  const type = (rec.type || 'TXT').toUpperCase()
  const priority = rec.priority != null && String(rec.priority).trim() !== '' ? String(rec.priority) : null
  const ttl = rec.ttl != null && String(rec.ttl).trim() !== '' ? String(rec.ttl) : null
  const showPriority = type === 'MX' && priority

  const copyAll = () => {
    const lines = [
      `Eintrag ${index + 1}: ${rec.record || type}`,
      `Typ (Type): ${type}`,
      `Name (Host): ${rec.name ?? ''}`,
      `Wert (Value): ${rec.value ?? ''}`,
      ...(showPriority ? [`Priorität (Priority): ${priority}`] : []),
      ...(ttl ? [`TTL: ${ttl}`] : []),
    ]
    copyText(lines.join('\n'))
    notifySuccess('Alle Felder dieses Eintrags kopiert')
  }

  return (
    <article className="domain-dns-record">
      <header className="domain-dns-record-header">
        <div className="text-left min-w-0">
          <p className="domain-dns-record-eyebrow">
            Eintrag {index + 1} von {total}
            {rec.record && (
              <span className="domain-dns-record-kind">{rec.record}</span>
            )}
          </p>
          <p className="domain-dns-record-purpose">{recordPurpose(rec)}</p>
        </div>
        <button type="button" className="domain-dns-copy-all-btn" onClick={copyAll}>
          <Copy className="w-3.5 h-3.5" />
          Alles kopieren
        </button>
      </header>

      <div className="domain-dns-fields">
        <DnsFieldRow label="Typ" godaddyLabel="Type" value={type} />
        <DnsFieldRow label="Name" godaddyLabel="Name" value={rec.name} emphasize />
        <DnsFieldRow label="Wert" godaddyLabel="Value" value={rec.value} emphasize />
        {showPriority && (
          <DnsFieldRow label="Priorität" godaddyLabel="Priority" value={priority} />
        )}
        {ttl && <DnsFieldRow label="TTL" godaddyLabel="TTL" value={ttl} />}
      </div>

      {rec.status && rec.status !== 'not_started' && (
        <p className="domain-dns-record-status text-[10px] text-slate-500 mt-2 text-left">
          Resend-Status dieses Records: <span className="text-slate-400">{rec.status}</span>
        </p>
      )}
    </article>
  )
}

type Props = {
  domainName: string
  records: DnsRecord[]
}

export default function DnsRecordGuide({ domainName, records }: Props) {
  if (!records.length) return null

  return (
    <div className="domain-dns-records">
      <p className="domain-dns-records-title">
        Schritt 2: Genau diese Werte bei GoDaddy / IONOS / Cloudflare eintragen
      </p>
      <p className="domain-dns-records-hint">
        Für Domain <strong className="text-slate-300">{domainName}</strong>: Bei deinem Anbieter{' '}
        <strong className="text-slate-300">DNS verwalten</strong> →{' '}
        <strong className="text-slate-300">Eintrag hinzufügen</strong> — unten{' '}
        {records.length} mal wiederholen (jede Karte = ein Eintrag).
      </p>

      <div className="domain-dns-godaddy-cheatsheet">
        <p className="domain-dns-godaddy-cheatsheet-title">Zuordnung (GoDaddy-Beispiel)</p>
        <ul className="domain-dns-godaddy-cheatsheet-list">
          <li>
            <span className="text-brand-300">Typ</span> → Feld <strong>Type</strong> (z. B. TXT, CNAME, MX)
          </li>
          <li>
            <span className="text-brand-300">Name</span> → Feld <strong>Name</strong> (manchmal „Host“)
          </li>
          <li>
            <span className="text-brand-300">Wert</span> → Feld <strong>Value</strong> (manchmal „Points to“ / „Daten“)
          </li>
          <li>
            <span className="text-brand-300">Priorität</span> → nur bei <strong>MX</strong>, Zahl z. B. 10
          </li>
        </ul>
      </div>

      <div className="domain-dns-record-list">
        {records.map((rec, i) => (
          <DnsRecordCard key={`${rec.type}-${rec.name}-${i}`} rec={rec} index={i} total={records.length} />
        ))}
      </div>
    </div>
  )
}
