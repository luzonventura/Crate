// Usuario y contraseña de Soulseek. La contraseña va al Administrador de credenciales de
// Windows: se puede escribir o borrar, pero la interfaz nunca la recibe.

import { useId, useState, type FormEvent } from 'react'

import { api, errorText } from '../api/bridge'
import type { SettingsView } from '../api/types'
import { useApp } from '../state/context'

export function AccountForm({ view, compact = false }: { view: SettingsView; compact?: boolean }) {
  const { setSettings, notify } = useApp()
  const userId = useId()
  const passId = useId()
  const [user, setUser] = useState(view.values.soulseek_user)
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const dirty = user.trim() !== view.values.soulseek_user || password !== ''

  const save = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      setSettings(await api.setAccount(user.trim(), password || null))
      setPassword('')
      notify('Cuenta de Soulseek guardada.', 'ok')
    } catch (err) {
      setError(errorText(err, 'No se ha podido guardar la cuenta.'))
    } finally {
      setBusy(false)
    }
  }

  const forget = async () => {
    setBusy(true)
    try {
      setSettings(await api.setAccount(user.trim(), ''))
      notify('Contraseña borrada del equipo.')
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={save} className="space-y-4">
      <div className={`grid gap-4 ${compact ? 'sm:grid-cols-2' : 'max-w-xl sm:grid-cols-2'}`}>
        <div>
          <label htmlFor={userId} className="label block">
            Usuario
          </label>
          <input
            id={userId}
            className="field mt-2"
            autoComplete="username"
            spellCheck={false}
            value={user}
            maxLength={64}
            onChange={(e) => setUser(e.target.value)}
          />
        </div>
        <div>
          <label htmlFor={passId} className="label flex items-center gap-2">
            Contraseña
            <span className={view.has_password ? 'text-ok' : ''}>
              {view.has_password ? '· guardada' : '· sin guardar'}
            </span>
          </label>
          <input
            id={passId}
            type="password"
            className="field mt-2"
            autoComplete="new-password"
            placeholder={view.has_password ? '•••••••• (escribe para cambiarla)' : ''}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <button type="submit" className="btn-primary" disabled={!dirty || busy || !user.trim()}>
          Guardar cuenta
        </button>
        {view.has_password && (
          <button type="button" className="btn-danger" disabled={busy} onClick={forget}>
            Olvidar contraseña
          </button>
        )}
        {error && (
          <p role="alert" className="text-xs text-bad">
            {error}
          </p>
        )}
      </div>
    </form>
  )
}
