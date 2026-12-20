import { useState, type FormEvent } from 'react'
import { logIn } from '../api'
import { useStore } from '../store'
import { useTitle } from '../ui/parts'

export function LoginPage() {
  useTitle('Anmelden')
  const { reload, loading, problem } = useStore()
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    setBusy(true)
    setError(null)
    try {
      await logIn(String(new FormData(form).get('password')))
      reload()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason))
      form.querySelector<HTMLInputElement>('[name=password]')?.select()
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="start">
      <img src="/logo.svg" alt="" width="96" height="96" />
      <h1>Card Manager</h1>
      <form onSubmit={submit} className="login">
        {/* Passwortmanager ordnen das Passwort über den Benutzernamen zu. */}
        <input type="text" name="username" autoComplete="username" value="card-manager" readOnly hidden />
        <label htmlFor="password">Passwort</label>
        <input id="password" name="password" type="password" autoComplete="current-password" required autoFocus />
        <button className="button primary" disabled={busy || loading}>{busy || loading ? 'Einen Moment …' : 'Anmelden'}</button>
        {(error ?? problem) && <p className="error" role="alert">{error ?? problem}</p>}
      </form>
    </main>
  )
}
