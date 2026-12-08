import { createContext, useContext, useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { createClient } from '@supabase/supabase-js'
import { ArrowRight, Building2, Eye, EyeOff, LockKeyhole, Mail } from 'lucide-react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { ApiError, request } from './api'
import './auth.css'

type Session = { access_token: string; user: { email?: string } }
const localAuth = import.meta.env.DEV && import.meta.env.VITE_LOCAL_AUTH === 'true'
const sessionKey = 'queueless-local-session'
type Role = 'customer' | 'operator' | 'organization_admin'
type Profile = { id: string; memberships: { id: string; name: string; roles: Role[] }[] }

const roleLinks = {
  customer: { path: 'customer', title: 'Customer', description: 'Access approved service queues and your own digital tokens.' },
  operator: { path: 'operator', title: 'Operator', description: 'Operate counters assigned to you within your organization.' },
  organization_admin: { path: 'admin', title: 'Organization admin', description: 'Manage customer and operator memberships within your organization.' },
} satisfies Record<Role, { path: string; title: string; description: string }>

const url = import.meta.env.VITE_SUPABASE_URL
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY
const client = (() => {
  if (localAuth || !url || typeof key !== 'string') return null
  try {
    const project = new URL(url)
    if (project.protocol !== 'https:' || project.username || project.password
        || project.pathname !== '/' || project.search || project.hash) return null
    const legacyRole = () => {
      const payload = key.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
      return JSON.parse(atob(payload)).role
    }
    if (!key.startsWith('sb_publishable_') && legacyRole() !== 'anon') return null
    return createClient(project.origin, key, { auth: { flowType: 'pkce' } })
  } catch {
    return null
  }
})()

const AuthContext = createContext<{
  session: Session | null
  profile: Profile | null
  loading: boolean
  error: string
  retry: () => void
  localSession: (session: Session | null) => void
}>({ session: null, profile: null, loading: true, error: '', retry: () => {}, localSession: () => {} })

export function useAuth() {
  return useContext(AuthContext)
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(() => {
    if (!localAuth) return null
    try {
      const saved = sessionStorage.getItem(sessionKey)
      return saved ? JSON.parse(saved) : null
    } catch {
      return null
    }
  })
  const [restoring, setRestoring] = useState(Boolean(client))
  const [attempt, setAttempt] = useState(0)
  const [loaded, setLoaded] = useState<{ token: string; profile: Profile | null; error: string; attempt: number }>()

  useEffect(() => {
    const subscription = client?.auth.onAuthStateChange((_event, next) => {
      setSession(next)
      setRestoring(false)
    })
    return () => subscription?.data.subscription.unsubscribe()
  }, [])

  const token = session?.access_token
  const result = loaded?.token === token && loaded?.attempt === attempt ? loaded : undefined

  useEffect(() => {
    if (!token) return
    let current = true
    void request<Profile>('/me', { headers: { Authorization: `Bearer ${token}` }, cache: 'no-store' })
      .then(profile => { if (current) setLoaded({ token, profile, error: '', attempt }) })
      .catch((failure: unknown) => {
        if (!current) return
        const error = failure instanceof ApiError && failure.status === 401
          ? 'Your session could not be verified. Sign out and sign in again.'
          : 'Your account is temporarily unavailable.'
        setLoaded({ token, profile: null, error, attempt })
      })
    return () => { current = false }
  }, [token, attempt])

  return <AuthContext.Provider value={{
    session, profile: result?.profile ?? null, loading: restoring || Boolean(token && !result),
    error: result?.error ?? '', retry: () => setAttempt(value => value + 1),
    localSession: next => {
      if (!localAuth) return
      if (next) sessionStorage.setItem(sessionKey, JSON.stringify(next))
      else sessionStorage.removeItem(sessionKey)
      setSession(next)
    },
  }}>{children}</AuthContext.Provider>
}

export function AccountNavigation() {
  const { session } = useAuth()
  return session ? <Link to="/account" className="login-link">My account</Link>
    : <Link to="/login" className="login-link">Login</Link>
}

function AuthPanel({ title, children }: { title: string; children: ReactNode }) {
  return <main id="main" className="shell auth-page">
    <section className="auth-panel">
      <span className="tile-icon"><LockKeyhole size={20} aria-hidden="true" /></span>
      <h1>{title}</h1>
      {children}
    </section>
  </main>
}

export function AuthForm({ register = false, operator = false }: { register?: boolean; operator?: boolean }) {
  const { session, loading, profile, error: profileError, localSession } = useAuth()
  const location = useLocation()
  const base = operator ? '/operator' : ''
  const next = new URLSearchParams(location.search).get('next') ?? ''
  const destination = /^\/businesses\/[a-f0-9-]{36}$/i.test(next) ? next : '/account/customer'
  const query = destination === next ? '?next=' + encodeURIComponent(next) : ''
  const callbackError = [location.search, location.hash.slice(1)].some(value => {
    const params = new URLSearchParams(value)
    return params.has('error') || params.has('error_code')
  })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [visible, setVisible] = useState(false)
  const [recover, setRecover] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if ((!client && !localAuth) || busy) return
    const form = new FormData(event.currentTarget)
    const credentials = { email: String(form.get('email')).trim(), password: String(form.get('password') ?? '') }
    setError('')
    if (register && !recover && credentials.password !== form.get('confirm')) {
      setError('Enter the same password in both fields.')
      return
    }
    setBusy(true)
    try {
      if (recover && client) {
        const result = await client.auth.resetPasswordForEmail(credentials.email, {
          redirectTo: window.location.origin + '/reset-password',
        })
        if (result.error) throw result.error
        setNotice('If the address is registered, you’ll receive a reset link. Open it in this browser.')
      } else if (localAuth) {
        localSession(await request<Session>(register ? '/local/register' : '/local/login', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(credentials),
        }))
      } else if (register && client) {
        const result = await client.auth.signUp({
          ...credentials, options: { emailRedirectTo: window.location.origin + base + '/login' +
            (operator ? '?setup=1' : query) },
        })
        if (result.error) throw result.error
        if (!result.data.session) setNotice('Check your email for a verification link. Open it in this browser to continue.')
      } else if (client) {
        const result = await client.auth.signInWithPassword(credentials)
        if (result.error) throw result.error
      }
    } catch (failure) {
      const code = typeof failure === 'object' && failure && 'code' in failure ? failure.code : null
      setError(code === 'email_not_confirmed' ? 'Verify your email before signing in.' :
        recover ? 'Could not request a reset. Please try again.' :
        register ? 'Could not create the account. Check your details or sign in to an existing account.' :
        'Could not sign in. Check your email and password.')
    } finally {
      setBusy(false)
    }
  }

  if (session && !loading && profile) {
    if (!operator) return <Navigate to={destination} replace />
    if (profile.memberships.some(item => item.roles.includes('operator'))) return <Navigate to="/account/operator" replace />
    if (profile.memberships.some(item => item.roles.includes('organization_admin'))) return <Navigate to="/account/admin" replace />
    if (register || new URLSearchParams(location.search).has('setup')) return <Navigate to="/business/setup" replace />
    return <AuthPanel title="Business access unavailable"><p>Your account does not have a business role.</p>
      <Link className="text-link" to="/business/setup">Activate an approved business</Link>
      <Link className="text-link" to="/account/customer">Open customer workspace</Link></AuthPanel>
  }
  const title = recover ? 'Reset your password' : operator
    ? register ? 'Create a business account' : 'Sign in to your business workspace'
    : register ? 'Create your customer account' : 'Sign in to QueueLess'
  return <AuthPanel title={title}>
    {operator && <p className="auth-lane"><Building2 size={17} /> Business workspace</p>}
    {!client && !localAuth ? <p>Sign-in is unavailable in this environment.</p> :
      profileError ? <><p role="alert">{profileError}</p><Link to="/account">Open account</Link></> :
      loading ? <p role="status">Restoring your session…</p> :
      notice ? <><p className="auth-inbox" role="status"><Mail size={20} aria-hidden="true" />{notice}</p>
        {register ? <Link className="text-link" to={base + '/login' + query}>Back to sign in</Link> :
          <button type="button" className="text-link auth-recovery"
            onClick={() => { setNotice(''); setRecover(false) }}>Back to sign in</button>}</> :
      <>
        {callbackError && <p className="error" role="alert">This verification link could not be used. Sign in if you already verified your email.</p>}
        <p>{recover ? 'Enter your account email to request a secure reset link.' : register && operator
          ? 'Create your personal login, then enter the activation code provided for your business.'
          : register ? 'Create an account to join queues and track your turn.' : 'Use your email and password to continue.'}</p>
        <form onSubmit={event => void submit(event)}>
          <label>{operator ? 'Work email address' : 'Email address'}<input name="email" type="email" autoComplete="email" required /></label>
          {!recover && <>
            <div className="password-field"><label>Password<input name="password" type={visible ? 'text' : 'password'}
              autoComplete={register ? 'new-password' : 'current-password'} minLength={register ? 10 : undefined}
              maxLength={128} required /></label>
              <button type="button" onClick={() => setVisible(value => !value)} aria-label={visible ? 'Hide password' : 'Show password'}>
                {visible ? <EyeOff size={19} /> : <Eye size={19} />}</button></div>
            {register && <><label>Confirm password<input name="confirm" type={visible ? 'text' : 'password'}
              autoComplete="new-password" required /></label><small>Use 10 or more characters.</small></>}
          </>}
          {error && <p className="error" role="alert">{error}</p>}
          <button className="button primary" disabled={busy} type="submit">
            {busy ? 'Please wait…' : recover ? 'Send reset link' : register ? 'Create account' : 'Sign in'} <ArrowRight size={16} aria-hidden="true" />
          </button>
        </form>
        {client && !register && <button type="button" className="text-link auth-recovery"
          onClick={() => { setRecover(value => !value); setError('') }}>{recover ? 'Back to sign in' : 'Forgot password?'}</button>}
        <div className="auth-switch">
          <Link className="text-link" to={base + (register ? '/login' : '/register') + query}>{register ? 'Already registered? Sign in' : 'Create an account'}</Link>
          <Link className="text-link" to={(operator ? '' : '/operator') + (register ? '/register' : '/login')}>{operator ? 'Customer access' : 'Business operator access'}</Link>
        </div>
      </>}
  </AuthPanel>
}

export function ResetPassword() {
  const { session, loading } = useAuth()
  const [result, setResult] = useState('')
  const [busy, setBusy] = useState(false)
  const [saved, setSaved] = useState(false)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || !client || !session) return
    const form = new FormData(event.currentTarget)
    if (form.get('password') !== form.get('confirm')) {
      setResult('Enter the same password in both fields.')
      return
    }
    setBusy(true)
    try {
      const response = await client.auth.updateUser({ password: String(form.get('password')) })
      if (response.error) throw response.error
      setSaved(true)
      setResult('Your password was updated.')
    } catch {
      setResult('Could not update the password. Request a new reset link and try again.')
    } finally {
      setBusy(false)
    }
  }
  return <AuthPanel title="Choose a new password">
    {loading ? <p role="status">Checking your session…</p> : !session || !client
      ? <p>Open a valid reset link in the browser where you requested it.</p> : !saved &&
      <form onSubmit={event => void submit(event)}>
        <label>New password<input name="password" type="password" autoComplete="new-password" minLength={10} maxLength={128} required /></label>
        <label>Confirm password<input name="confirm" type="password" autoComplete="new-password" required /></label>
        <button className="button primary" disabled={busy}>Update password</button>
      </form>}
    {result && <p role="status">{result}</p>}
    <Link className="text-link" to={saved ? '/account' : '/login'}>{saved ? 'Open your account' : 'Back to sign in'}</Link>
  </AuthPanel>
}

export function Unauthorized() {
  return <AuthPanel title="Access unavailable"><p>This area requires an organization role you do not have.</p>
    <Link to="/account" className="text-link">Back to your account</Link></AuthPanel>
}

export function Account({ role }: { role?: Role }) {
  const { loading, session, profile, error, retry, localSession } = useAuth()
  const [signingOut, setSigningOut] = useState(false)
  const [logoutError, setLogoutError] = useState('')

  async function logout() {
    setSigningOut(true)
    setLogoutError('')
    try {
      if (localAuth) localSession(null)
      const result = await client?.auth.signOut({ scope: 'local' })
      if (result?.error) throw result.error
    } catch {
      setLogoutError('Could not sign out. Try again.')
    } finally {
      setSigningOut(false)
    }
  }

  if (!loading && !session) return <Navigate to="/login" replace />
  const authorized = profile?.memberships.filter(item => !role || item.roles.includes(role)) ?? []
  if (role && profile && !authorized.length) return <Navigate to="/unauthorized" replace />
  return <AuthPanel title={role ? roleLinks[role].title : 'Your QueueLess account'}>
    {loading && <p role="status">Loading your account…</p>}
    {error && <><p className="error" role="alert">{error}</p><button className="button outline" onClick={retry}>Retry</button></>}
    {profile && <>
      {role ? <p>{roleLinks[role].description}</p> : <>
        <p>Choose an area available through your organization memberships.</p>
        <p>Profile UUID <code className="profile-id">{profile.id}</code></p>
      </>}
      {!authorized.length ? <p>You have no organization memberships yet. An organization administrator can grant access.</p> :
        <ul className="auth-memberships">
          {authorized.map(item => <li key={item.id}><strong>{item.name}</strong>
            {!role && <div className="actions">{item.roles.map(entry =>
              <Link key={entry} className="text-link" to={'/account/' + roleLinks[entry].path}>{roleLinks[entry].title}</Link>
            )}</div>}</li>)}
        </ul>}
      {role && <Link className="text-link" to="/account">Back to your account</Link>}
    </>}
    {logoutError && <p className="error" role="alert">{logoutError}</p>}
    {session && <div className="auth-logout"><button className="button outline" disabled={signingOut} onClick={() => void logout()}>
      {signingOut ? 'Signing out…' : 'Sign out'}
    </button></div>}
  </AuthPanel>
}
