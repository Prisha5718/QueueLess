import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const { QLS_API_PROXY_TARGET } = loadEnv(mode, process.cwd(), 'QLS_')
  const { VITE_SUPABASE_PUBLISHABLE_KEY: key } = loadEnv(mode, process.cwd(), 'VITE_SUPABASE_')
  if (key && !key.startsWith('sb_publishable_')) {
    let role: unknown
    try { role = JSON.parse(Buffer.from(key.split('.')[1], 'base64url').toString('utf8')).role } catch { /* Invalid key. */ }
    if (role !== 'anon') throw new Error('Use only a Supabase publishable or legacy anon key in Vite.')
  }
  const proxy = { '/api': QLS_API_PROXY_TARGET || 'http://127.0.0.1:8010' }
  return {
    plugins: [react(), tailwindcss()],
    server: { proxy },
    preview: { proxy },
    build: { rolldownOptions: { output: {
      codeSplitting: { groups: [{ name: 'supabase', test: /node_modules[\\/]@supabase[\\/]/ }] },
    } } },
  }
})
