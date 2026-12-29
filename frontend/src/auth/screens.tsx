import { useState, useSyncExternalStore, type FormEvent } from 'react'
import { Link, Navigate } from 'react-router'
import { ArrowRight, Terminal } from 'lucide-react'
import { session } from '../app/runtime'
import { Pending, Problem } from '../components/ui'
import { MIN_NEW_PASSWORD_LENGTH, MAX_PASSWORD_LENGTH, NEW_PASSWORD_REQUIREMENT } from './passwordPolicy'

export const useSession = () => useSyncExternalStore(session.subscribe, session.getSnapshot)

export function LoginPage() {
  const state = useSession()
  const [error, setError] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const fields = new FormData(event.currentTarget)
    setBusy(true); setError(null)
    try { await session.login(String(fields.get('email')), String(fields.get('password'))) }
    catch (failure) { setError(failure) }
    finally { setBusy(false) }
  }
  if (state.kind === 'loading') return <Pending text="Restoring your session…" />
  if (state.kind === 'authenticated') return <Navigate to={state.user.must_change_password ? '/change-password' : '/'} replace />
  return <main className="login-screen">
    <section className="login-aside">
      <div className="brand"><span className="brand-icon"><Terminal size={21} /></span> CodeMentor AI</div>
      <div><p className="label">Programming workspace</p><h1>A place to practice,<br />one problem at a time.</h1><p>Work through classroom assignments with real test feedback and progressive hints.</p></div>
      <div className="login-foot">Python <span>·</span> C</div>
    </section>
    <section className="login-form"><div className="form-card">
      <h2>Sign in</h2><p className="muted">Use the account provided by your classroom administrator.</p>
      {state.notice && <p role="status" className="notice">{state.notice}</p>}
      <Problem error={error} />
      <form className="stack" onSubmit={submit}>
        <label>Email address<input autoComplete="username" name="email" type="email" required /></label>
        <label>Password<input autoComplete="current-password" name="password" type="password" required /></label>
        <button className="button primary" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'} <ArrowRight size={17} /></button>
      </form>
      <button className="button quiet" type="button" onClick={() => void session.restore()}>Restore existing session</button>
    </div></section>
  </main>
}

export function PasswordPage() {
  const state = useSession()
  const [error, setError] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    if (fields.get('new') !== fields.get('confirm')) { setError(new Error('The new passwords do not match.')); return }
    if (busy) return
    setBusy(true); setError(null)
    try { await session.changePassword(String(fields.get('current')), String(fields.get('new'))) }
    catch (failure) { setError(failure) }
    finally { setBusy(false) }
  }
  if (state.kind === 'loading') return <Pending />
  if (state.kind !== 'authenticated') return <Navigate to="/login" replace />
  return <main className="center-screen"><div className="card form-card">
    <h1>Change password</h1>
    <p className="muted">{state.user.must_change_password ? 'Set a new password before opening the workspace.' : 'Changing your password signs you out of all sessions.'}</p>
    <Problem error={error} />
    <form className="stack" onSubmit={submit}>
      <label>Current password<input name="current" type="password" autoComplete="current-password" required /></label>
      <p id="new-password-requirement" className="muted small">{NEW_PASSWORD_REQUIREMENT}</p>
      <label>New password<input aria-describedby="new-password-requirement" name="new" type="password" autoComplete="new-password" minLength={MIN_NEW_PASSWORD_LENGTH} maxLength={MAX_PASSWORD_LENGTH} required /></label>
      <label>Confirm new password<input name="confirm" type="password" autoComplete="new-password" minLength={MIN_NEW_PASSWORD_LENGTH} maxLength={MAX_PASSWORD_LENGTH} required /></label>
      <button className="button primary" disabled={busy}>{busy ? 'Updating…' : 'Update password'}</button>
    </form>
    {state.user.must_change_password
      ? <button className="button quiet" onClick={() => void session.logout().catch(setError)}>Sign out</button>
      : <Link className="button quiet" to="/account">Back to account</Link>}
  </div></main>
}
