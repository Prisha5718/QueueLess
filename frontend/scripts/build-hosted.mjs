import { writeFile } from 'node:fs/promises'
import { build, loadEnv } from 'vite'

const env = loadEnv('production', process.cwd(), 'VITE_')

function endpoint(name, path) {
  let url
  try {
    url = new URL(env[name])
  } catch {
    throw new Error(name + ' requires an HTTPS URL')
  }
  if (url.protocol !== 'https:' || ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname) ||
    url.username || url.password || url.search || url.hash || url.pathname.replace(/\/$/, '') !== path) {
    throw new Error(name + ' requires an HTTPS URL with the documented path')
  }
  return url.origin
}

const api = endpoint('VITE_API_BASE_URL', '/api/v1')
const supabase = endpoint('VITE_SUPABASE_URL', '')
if (!env.VITE_SUPABASE_PUBLISHABLE_KEY) throw new Error('Configure the Supabase public browser key')
process.env.VITE_HOSTED_MODE = 'true'
await build({ mode: 'production' })
const csp = [
  "default-src 'self'", "script-src 'self'", "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data:", "font-src 'self'", `connect-src 'self' ${api} ${supabase}`,
  "object-src 'none'", "base-uri 'none'", "frame-ancestors 'none'", "form-action 'self'",
].join('; ')

await writeFile('dist/_headers', `/*
  Content-Security-Policy: ${csp}
  X-Content-Type-Options: nosniff
  X-Frame-Options: DENY
  Referrer-Policy: no-referrer
  Permissions-Policy: camera=(), microphone=(), geolocation=()
`)
