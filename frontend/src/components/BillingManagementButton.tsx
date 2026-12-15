import { useState } from 'react'
import { api } from '../lib/api'

export default function BillingManagementButton() {
  const [opening, setOpening] = useState(false)
  const [error, setError] = useState('')
  async function openPortal() {
    setOpening(true)
    setError('')
    try {
      const { portal_url } = await api.createBillingPortal()
      window.location.assign(portal_url)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Abonnementverwaltung derzeit nicht verfügbar.')
    } finally {
      setOpening(false)
    }
  }
  return <div>
    <button type="button" className="btn-secondary text-sm" disabled={opening} onClick={() => void openPortal()}>
      {opening ? 'Verwaltung wird geöffnet…' : 'Abo verwalten / kündigen'}
    </button>
    <p className="text-xs text-slate-400 mt-2">Rechnungen, Zahlungsmethode und Kündigung bei Stripe.</p>
    {error && <p role="alert" className="text-sm text-red-300 mt-2">{error}</p>}
  </div>
}
