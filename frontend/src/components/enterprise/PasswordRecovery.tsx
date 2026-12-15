import { useState, type FormEvent } from 'react'
import { getSupabase } from '../../lib/supabase'
import Logo from '../Logo'

type Props = { onComplete: () => void; onCancel: () => void }

/** Recovery is available before workspace registration and subscription checks. */
export default function PasswordRecovery({ onComplete, onCancel }: Props) {
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (password.length < 8 || !/[a-zA-Z]/.test(password) || !/[0-9]/.test(password)) {
      setError('Bitte mindestens 8 Zeichen, einen Buchstaben und eine Zahl verwenden.')
      return
    }
    if (password !== confirmation) { setError('Die Passwörter stimmen nicht überein.'); return }
    const sb = getSupabase()
    if (!sb) { setError('Anmeldung derzeit nicht verfügbar. Bitte versuche es später erneut.'); return }
    setBusy(true)
    setError('')
    try {
      const { error: updateError } = await sb.auth.updateUser({ password })
      if (updateError) throw updateError
      setPassword('')
      setConfirmation('')
      onComplete()
    } catch {
      setError('Das Passwort konnte nicht gespeichert werden. Prüfe die Passwortanforderungen oder fordere einen neuen Link an.')
    } finally { setBusy(false) }
  }

  return (
    <div className="auth-gateway-page">
      <div className="auth-gateway-shell fancy-modal">
        <div className="auth-gateway-brand"><Logo size="md" showTagline={false} /></div>
        <h1 className="auth-gateway-title">Neues Passwort festlegen</h1>
        <p className="auth-gateway-sub">Mindestens 8 Zeichen mit einem Buchstaben und einer Zahl.</p>
        <form onSubmit={submit} className="space-y-4 mt-6">
          <label className="block">Neues Passwort
            <input className="input mt-1" type="password" autoComplete="new-password" required minLength={8}
              value={password} onChange={event => setPassword(event.target.value)} disabled={busy} />
          </label>
          <label className="block">Passwort wiederholen
            <input className="input mt-1" type="password" autoComplete="new-password" required minLength={8}
              value={confirmation} onChange={event => setConfirmation(event.target.value)} disabled={busy} />
          </label>
          {error && <p role="alert" className="text-sm text-red-300">{error}</p>}
          <button type="submit" className="btn-primary w-full" disabled={busy}>
            {busy ? 'Wird gespeichert…' : 'Passwort speichern'}
          </button>
          <button type="button" className="btn-secondary w-full" disabled={busy} onClick={onCancel}>Zur Anmeldung</button>
        </form>
      </div>
    </div>
  )
}
