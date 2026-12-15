import { useCallback, useEffect, useState } from 'react'
import { Loader2, RefreshCw, Trash2, UserPlus, Users } from 'lucide-react'
import { api, type TeamMemberEnterprise } from '../../lib/api'
import { isJwtMode } from '../../lib/auth'
import { notifyApiError, notifySuccess } from '../../lib/notify'
import { useAuthOptional } from './AuthProvider'

const ROLE_LABELS: Record<string, string> = {
  owner: 'Owner',
  admin: 'Admin',
  member: 'Mitglied',
}

type Props = {
  active: boolean
}

export default function WorkspaceTeamSection({ active }: Props) {
  const auth = useAuthOptional()
  const [items, setItems] = useState<TeamMemberEnterprise[]>([])
  const [loading, setLoading] = useState(false)
  const [loaded, setLoaded] = useState(false)
  const [saving, setSaving] = useState(false)
  const [email, setEmail] = useState('')
  const [role, setRole] = useState<'member' | 'admin' | 'owner'>('member')

  const canManage =
    !isJwtMode() || auth?.me?.tenant.role === 'owner' || auth?.me?.tenant.role === 'admin'

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.getTeamMembers()
      setItems(res.items)
      setLoaded(true)
    } catch (e) {
      notifyApiError(e, 'Team konnte nicht geladen werden')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (active && !loaded) load()
  }, [active, loaded, load])

  const invite = async () => {
    if (!email.trim()) return
    setSaving(true)
    try {
      const res = await api.inviteTeamMember({
        email: email.trim(),
        role,
      })
      setItems(prev => [...prev, res.member])
      setEmail('')
      notifySuccess(
        res.invited
          ? `Einladung an ${res.member.email || email} gesendet`
          : `${res.member.display_name} zum Team hinzugefügt`,
      )
    } catch (e) {
      notifyApiError(e, 'Einladung fehlgeschlagen')
    } finally {
      setSaving(false)
    }
  }

  const changeRole = async (member: TeamMemberEnterprise, newRole: string) => {
    try {
      const updated = await api.updateTeamMember(member.id, { role: newRole })
      setItems(prev => prev.map(m => (m.id === member.id ? updated : m)))
      notifySuccess('Rolle aktualisiert')
    } catch (e) {
      notifyApiError(e, 'Rolle konnte nicht geändert werden')
    }
  }

  const remove = async (member: TeamMemberEnterprise) => {
    if (!confirm(`${member.display_name} wirklich aus dem Team entfernen?`)) return
    try {
      await api.removeTeamMember(member.id)
      setItems(prev => prev.filter(m => m.id !== member.id))
      notifySuccess('Teammitglied entfernt')
    } catch (e) {
      notifyApiError(e, 'Entfernen fehlgeschlagen')
    }
  }

  if (!isJwtMode()) {
    return (
      <div className="space-y-3">
        <h3 className="text-sm font-semibold text-slate-300 flex items-center gap-2">
          <Users className="w-4 h-4" />
          Team
        </h3>
        <p className="text-sm text-slate-500">
          Team-Verwaltung ist im Enterprise-JWT-Modus aktiv. Setze{' '}
          <code className="text-xs bg-slate-800 px-1 rounded">VITE_AUTH_MODE=jwt</code> und{' '}
          <code className="text-xs bg-slate-800 px-1 rounded">TENANT_AUTH_MODE=jwt</code> am Backend.
        </p>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-300 flex items-center gap-2">
            <Users className="w-4 h-4" />
            Team & Rollen
          </h3>
          <p className="text-xs text-slate-500 mt-1 max-w-lg">
            Kollegen per E-Mail einladen. Owner und Admin verwalten Zugriffe auf diesen Workspace.
          </p>
        </div>
        <button
          type="button"
          onClick={load}
          disabled={loading}
          className="btn-secondary text-xs flex items-center gap-1.5 shrink-0"
        >
          {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
          Aktualisieren
        </button>
      </div>

      {canManage && (
        <div className="rounded-xl border border-slate-800/80 bg-slate-900/40 p-4 space-y-3">
          <p className="text-xs text-slate-500 flex items-center gap-1.5">
            <UserPlus className="w-3.5 h-3.5" />
            Mitglied einladen
          </p>
          <div className="flex flex-wrap gap-2">
            <input
              className="input flex-1 min-w-[200px]"
              type="email"
              placeholder="name@firma.de"
              value={email}
              onChange={e => setEmail(e.target.value)}
            />
            <select
              className="input w-auto min-w-[120px]"
              value={role}
              onChange={e => setRole(e.target.value as typeof role)}
            >
              <option value="member">Mitglied</option>
              <option value="admin">Admin</option>
              {auth?.me?.tenant.role === 'owner' && <option value="owner">Owner</option>}
            </select>
            <button
              type="button"
              className="btn-primary text-sm"
              disabled={saving || !email.trim()}
              onClick={invite}
            >
              {saving ? 'Senden…' : 'Einladen'}
            </button>
          </div>
        </div>
      )}

      {loading && !loaded && (
        <div className="flex items-center gap-2 text-slate-500 text-sm py-4">
          <Loader2 className="w-4 h-4 animate-spin" />
          Team laden…
        </div>
      )}

      <ul className="space-y-2">
        {items.map(m => (
          <li
            key={m.id}
            className="flex flex-wrap items-center gap-2 py-2.5 px-3 rounded-xl border border-slate-800/80 bg-slate-900/50 text-sm"
          >
            <div className="flex-1 min-w-[140px]">
              <p className="text-slate-200 font-medium">
                {m.display_name}
                {m.is_self && (
                  <span className="text-[10px] text-brand-400 ml-2">(Sie)</span>
                )}
              </p>
              {m.email && <p className="text-xs text-slate-500">{m.email}</p>}
            </div>
            {canManage && !m.is_self ? (
              <select
                className="input text-xs py-1.5 w-auto"
                value={m.role}
                onChange={e => changeRole(m, e.target.value)}
              >
                <option value="member">Mitglied</option>
                <option value="admin">Admin</option>
                {(auth?.me?.tenant.role === 'owner' || m.role === 'owner') && (
                  <option value="owner">Owner</option>
                )}
              </select>
            ) : (
              <span className="text-xs text-slate-500 px-2 py-1 rounded-lg bg-slate-800/60">
                {ROLE_LABELS[m.role] ?? m.role}
              </span>
            )}
            {canManage && !m.is_self && (
              <button
                type="button"
                className="p-1.5 text-slate-500 hover:text-red-400"
                onClick={() => remove(m)}
                aria-label="Entfernen"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            )}
          </li>
        ))}
        {loaded && items.length === 0 && (
          <p className="text-sm text-slate-500 py-2">Noch keine Teammitglieder.</p>
        )}
      </ul>
    </div>
  )
}
