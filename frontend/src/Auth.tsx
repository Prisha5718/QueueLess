import { hosted } from './deployment'
import { createContext, useContext, useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { createClient, type Session } from '@supabase/supabase-js'
import { ArrowRight, LockKeyhole, Mail } from 'lucide-react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { ApiError, request } from './api'
import './auth.css'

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
  if (!url || typeof key !== 'string') return null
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
}>({ session: null, profile: null, loading: true, error: '', retry: () => {} })

export function useAuth() {
  return useContext(AuthContext)
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null)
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

export function AuthForm({ register = false }: { register?: boolean }) {
  const { session, loading } = useAuth()
  const location = useLocation()
  const callbackError = [location.search.slice(1), location.hash.slice(1)].some(value => {
    const params = new URLSearchParams(value)
    return params.has('error') || params.has('error_code')
  })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [inbox, setInbox] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!client || busy) return
    setBusy(true)
    setError('')
    const form = new FormData(event.currentTarget)
    const credentials = { email: String(form.get('email')).trim(), password: String(form.get('password')) }
    try {
      if (register) {
        const result = await client.auth.signUp({
          ...credentials, options: { emailRedirectTo: window.location.origin + '/login' },
        })
        if (result.error) throw result.error
        if (!result.data.session) setInbox(true)
      } else {
        const result = await client.auth.signInWithPassword(credentials)
        if (result.error) throw result.error
      }
    } catch (failure) {
      const code = typeof failure === 'object' && failure && 'code' in failure ? failure.code : null
      if (code === 'email_not_confirmed') setError('Verify your email before signing in.')
      else if (code === 'invalid_credentials') setError('Check your email and password and try again.')
      else setError(register ? 'Could not create the account. Check the password requirements or try again.' :
        'Could not sign in. Please try again.')
    } finally {
      setBusy(false)
    }
  }

  if (session) return <Navigate to="/account" replace />
  const title = register ? 'Create your account' : 'Sign in to QueueLess'
  return <AuthPanel title={title}>
    {!client ? <><p>Sign-in is unavailable in this environment.</p>{!hosted && <Link className="text-link" to="/demo">Try the public demo</Link>}</> :
      loading ? <p role="status">Restoring your session…</p> :
      inbox ? <><p className="auth-inbox" role="status"><Mail size={20} aria-hidden="true" />
        Check your email for a verification link. Open it in the same browser, then sign in.</p>
        <Link className="text-link" to="/login">Back to sign in</Link></> :
      <>
        {callbackError && <p className="error" role="alert">This verification link could not be used. Sign in if you already verified your email.</p>}
        <p>{register ? 'Verify your email to finish setting up your account.' : 'Use your email to access your QueueLess account.'}</p>
        <form onSubmit={event => void submit(event)}>
          <label>Email address<input name="email" type="email" autoComplete="email" required /></label>
          <label>Password<input name="password" type="password" autoComplete={register ? 'new-password' : 'current-password'}
            minLength={register ? 8 : undefined} required /></label>
          {register && <small>Use at least 8 characters.</small>}
          {error && <p className="error" role="alert">{error}</p>}
          <button className="button primary" disabled={busy} type="submit">
            {busy ? 'Please wait…' : register ? 'Create account' : 'Sign in'} <ArrowRight size={16} aria-hidden="true" />
          </button>
        </form>
        <Link className="text-link" to={register ? '/login' : '/register'}>{register ? 'Already registered? Sign in' : 'Create an account'}</Link>
      </>}
  </AuthPanel>
}

export function Unauthorized() {
  return <AuthPanel title="Access unavailable"><p>This area requires an organization role you do not have.</p>
    <Link to="/account" className="text-link">Back to your account</Link></AuthPanel>
}

export function Account({ role }: { role?: Role }) {
  const { loading, session, profile, error, retry } = useAuth()
  const [signingOut, setSigningOut] = useState(false)
  const [logoutError, setLogoutError] = useState('')

  async function logout() {
    setSigningOut(true)
    setLogoutError('')
    try {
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
