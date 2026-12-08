import { createContext, useContext, useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { createClient } from '@supabase/supabase-js'
import { ArrowRight, Building2, Eye, EyeOff, LockKeyhole, Mail } from 'lucide-react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { ApiError, request } from './api'
import { clearActivation, rememberActivation } from './activation'
import './auth.css'

type Session = { access_token: string; user: { email?: string; user_metadata?: { full_name?: unknown } } }
const localAuth = import.meta.env.DEV && import.meta.env.VITE_LOCAL_AUTH === 'true'
const sessionKey = 'queueless-local-session'
type Role = 'customer' | 'operator' | 'organization_admin'
type Profile = { id: string; memberships: { id: string; name: string; roles: Role[] }[] }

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

export function displayName(session: Session | null) {
  const name = session?.user.user_metadata?.full_name
  return typeof name === 'string' ? name.trim().slice(0, 100) : ''
}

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
  const base = operator ? '/business' : '/customer'
  const next = new URLSearchParams(location.search).get('next') ?? ''
  const destination = /^\/(?:customer\/)?businesses\/[a-f0-9-]{36}$/i.test(next) ? next : '/customer'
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
  const [provisional, setProvisional] = useState<Session | null>(null)

  async function verifyCode(current: Session, code: string) {
    await request('/businesses/activation/check', { method: 'POST', headers: {
      'Content-Type': 'application/json', Authorization: 'Bearer ' + current.access_token,
    }, body: JSON.stringify({ code }) })
    rememberActivation(current.access_token, code)
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if ((!client && !localAuth) || busy) return
    const form = new FormData(event.currentTarget)
    const credentials = { email: String(form.get('email')).trim(), password: String(form.get('password') ?? '') }
    const fullName = String(form.get('full_name') ?? '').trim()
    const activationCode = String(form.get('code') ?? '').trim()
    setError('')
    if (register && !fullName) {
      setError('Enter your full name.')
      return
    }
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
        const current = provisional ?? await request<Session>(register ? '/local/register' : '/local/login', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ ...credentials, ...(register && { full_name: fullName }) }),
        })
        if (register && operator) {
          setProvisional(current)
          await verifyCode(current, activationCode)
        }
        localSession(current)
      } else if (register && client) {
        const result = provisional ? null : await client.auth.signUp({
          ...credentials, options: { emailRedirectTo: window.location.origin + (operator ? '/operator/login' : '/login') +
            (operator ? '?setup=1' : query), data: { full_name: fullName } },
        })
        if (result?.error) throw result.error
        const current = provisional ?? result?.data.session
        if (!current) {
          setNotice(operator
            ? 'Verify your email in this browser, then enter your activation code when you set up the business.'
            : 'Check your email for a verification link. Open it in this browser to continue.')
        } else if (operator) {
          setProvisional(current)
          await verifyCode(current, activationCode)
        }
      } else if (client) {
        const result = await client.auth.signInWithPassword(credentials)
        if (result.error) throw result.error
      }
    } catch (failure) {
      const code = typeof failure === 'object' && failure && 'code' in failure ? failure.code : null
      if (operator && register && failure instanceof ApiError && [400, 429].includes(failure.status)) {
        setError(failure.message)
        return
      }
      setError(code === 'email_not_confirmed' ? 'Verify your email before signing in.' :
        recover ? 'Could not request a reset. Please try again.' :
        register ? 'Could not create the account. Check your details or sign in to an existing account.' :
        'Could not sign in. Check your email and password.')
    } finally {
      setBusy(false)
    }
  }

  if (session && !loading && profile && !busy && !error) {
    if (!operator) return <Navigate to={destination} replace />
    if (profile.memberships.some(item => item.roles.includes('operator'))) return <Navigate to="/business/queues" replace />
    if (profile.memberships.some(item => item.roles.includes('organization_admin'))) return <Navigate to="/business/settings" replace />
    if (register || new URLSearchParams(location.search).has('setup')) return <Navigate to="/business/setup" replace />
    return <AuthPanel title="Business access unavailable"><p>Your account does not have a business role.</p>
      <Link className="text-link" to="/business/setup">Activate an approved business</Link>
      <Link className="text-link" to="/customer">Open customer workspace</Link></AuthPanel>
  }
  const title = recover ? 'Reset your password' : operator
    ? register ? 'Create a business account' : 'Sign in to your business workspace'
    : register ? 'Create your customer account' : 'Sign in to QueueLess'
  return <AuthPanel title={title}>
    {operator && <p className="auth-lane"><Building2 size={17} /> Business workspace</p>}
    {!client && !localAuth ? <p>Sign-in is unavailable in this environment.</p> :
      profileError ? <><p role="alert">{profileError}</p><Link to="/customer/profile">Open account</Link></> :
      loading && !provisional ? <p role="status">Restoring your session…</p> :
      notice ? <><p className="auth-inbox" role="status"><Mail size={20} aria-hidden="true" />{notice}</p>
        {register ? <Link className="text-link" to={base + '/login' + query}>Back to sign in</Link> :
          <button type="button" className="text-link auth-recovery"
            onClick={() => { setNotice(''); setRecover(false) }}>Back to sign in</button>}</> :
      <>
        {callbackError && <p className="error" role="alert">This verification link could not be used. Sign in if you already verified your email.</p>}
        <p>{recover ? 'Enter your account email to request a secure reset link.' : register && operator
          ? 'Use your personal credentials and the activation code issued for your business.'
          : register ? 'Create an account to join queues and track your turn.' : 'Use your email and password to continue.'}</p>
        <form onSubmit={event => void submit(event)}>
          {register && <label>Full name<input name="full_name" autoComplete="name" maxLength={100} readOnly={Boolean(provisional)} required /></label>}
          <label>{operator ? 'Work email address' : 'Email address'}<input name="email" type="email" autoComplete="email" readOnly={Boolean(provisional)} required /></label>
          {!recover && <>
            <div className="password-field"><label>Password<input name="password" type={visible ? 'text' : 'password'}
              autoComplete={register ? 'new-password' : 'current-password'} minLength={register ? 10 : undefined}
              maxLength={128} readOnly={Boolean(provisional)} required /></label>
              <button type="button" onClick={() => setVisible(value => !value)} aria-label={visible ? 'Hide password' : 'Show password'}>
                {visible ? <EyeOff size={19} /> : <Eye size={19} />}</button></div>
            {register && <><label>Confirm password<input name="confirm" type={visible ? 'text' : 'password'}
              autoComplete="new-password" required /></label><small>Use 10 or more characters.</small></>}
          </>}
          {register && operator && <label>Business activation code<input name="code" type="password"
            autoComplete="off" minLength={40} maxLength={150} required />
            <small>Issued by QueueLess. Your personal password is used for daily sign-in.</small></label>}
          {register && <Link className="text-link" to="/privacy">Privacy information</Link>}
          {error && <p className="error" role="alert">{error}</p>}
          <button className="button primary" disabled={busy} type="submit">
            {busy ? 'Please wait…' : recover ? 'Send reset link' : register ? 'Create account' : 'Sign in'} <ArrowRight size={16} aria-hidden="true" />
          </button>
        </form>
        {client && !register && <button type="button" className="text-link auth-recovery"
          onClick={() => { setRecover(value => !value); setError('') }}>{recover ? 'Back to sign in' : 'Forgot password?'}</button>}
        <div className="auth-switch">
          <Link className="text-link" to={base + (register ? '/login' : '/register') + query}>{register ? 'Already registered? Sign in' : 'Create an account'}</Link>
          <Link className="text-link" to={(operator ? '/customer' : '/business') + (register ? '/register' : '/login')}>{operator ? 'Customer access' : 'Business operator access'}</Link>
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
    <Link className="text-link" to={saved ? '/customer/profile' : '/customer/login'}>{saved ? 'Open your account' : 'Back to sign in'}</Link>
  </AuthPanel>
}

export function Unauthorized() {
  return <AuthPanel title="Access unavailable"><p>This area requires an organization role you do not have.</p>
    <Link to="/customer/profile" className="text-link">Open my profile</Link></AuthPanel>
}

export function Account({ business = false }: { business?: boolean }) {
  const { loading, session, profile, error, retry, localSession } = useAuth()
  const [signingOut, setSigningOut] = useState(false)
  const [logoutError, setLogoutError] = useState('')

  async function logout() {
    setSigningOut(true)
    setLogoutError('')
    try {
      clearActivation()
      if (localAuth) localSession(null)
      const result = await client?.auth.signOut({ scope: 'local' })
      if (result?.error) throw result.error
    } catch {
      setLogoutError('Could not sign out. Try again.')
    } finally {
      setSigningOut(false)
    }
  }

  if (!loading && !session) return <Navigate to={business ? '/business/login' : '/customer/login'} replace />
  return <AuthPanel title={business ? 'Business account' : 'Your profile'}>
    {loading && <p role="status">Loading your account…</p>}
    {error && <><p className="error" role="alert">{error}</p><button className="button outline" onClick={retry}>Retry</button></>}
    {session && <dl className="profile-details">
      {displayName(session) && <div><dt>Name</dt><dd>{displayName(session)}</dd></div>}
      <div><dt>Email</dt><dd>{session.user.email}</dd></div>
    </dl>}
    {business && profile && <details><summary>Staff profile identifier</summary>
      <p>Share this identifier with your administrator when they add you to a business.</p>
      <code className="profile-id">{profile.id}</code>
    </details>}
    <Link className="text-link" to="/privacy">Privacy information</Link>
    {logoutError && <p className="error" role="alert">{logoutError}</p>}
    {session && <div className="auth-logout"><button className="button outline" disabled={signingOut} onClick={() => void logout()}>
      {signingOut ? 'Signing out…' : 'Sign out'}
    </button></div>}
  </AuthPanel>
}
