import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  if (mode === 'production') {
    if (!env.VITE_API_BASE_URL) throw new Error('VITE_API_BASE_URL must be set for a production build.')
    if (/localhost|127\.0\.0\.1/i.test(env.VITE_API_BASE_URL)) throw new Error('VITE_API_BASE_URL must point to the deployed HTTPS backend.')
  }
  return {
  base: mode === 'production' ? '/ResolveAI/' : '/',
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: false,
      },
    },
  },
  }
})
