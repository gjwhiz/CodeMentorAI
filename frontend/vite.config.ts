import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'
import tailwind from '@tailwindcss/vite'

const port = Number(process.env.FRONTEND_PORT ?? 5173)
const backendPort = Number(process.env.BACKEND_PORT ?? 8000)
const proxy = { '/api/v1': { target: `http://127.0.0.1:${backendPort}` } }

export default defineConfig({
  plugins: [react(), tailwind()],
  server: { host: '127.0.0.1', port, strictPort: true, proxy },
  preview: { host: '127.0.0.1', port, strictPort: true, proxy },
  test: { environment: 'jsdom', include: ['tests/**/*.test.{ts,tsx}'] },
})
