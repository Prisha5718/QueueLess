import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const { QLS_API_PROXY_TARGET } = loadEnv(mode, process.cwd(), 'QLS_')
  const proxy = { '/api': QLS_API_PROXY_TARGET || 'http://127.0.0.1:8010' }
  return { plugins: [react(), tailwindcss()], server: { proxy }, preview: { proxy } }
})
