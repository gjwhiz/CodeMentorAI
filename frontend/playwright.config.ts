import { defineConfig } from '@playwright/test'
import { fileURLToPath } from 'node:url'

const root = fileURLToPath(new URL('.', import.meta.url))
process.env.PLAYWRIGHT_BROWSERS_PATH ??= `${root}tmp/browsers`

export default defineConfig({
  testDir: 'e2e', outputDir: 'tmp/e2e/results', workers: 1, timeout: 100000,
  use: { baseURL: 'http://127.0.0.1:5174', browserName: 'chromium', actionTimeout: 10000, navigationTimeout: 15000 },
  webServer: [
    { command: 'tmp/r2-venv/bin/python -B ../frontend/e2e/serve.py', cwd: `${root}../backend`,
      url: 'http://127.0.0.1:8001/api/v1/ready', timeout: 60000, reuseExistingServer: false,
      gracefulShutdown: { signal: 'SIGTERM', timeout: 25000 } },
    { command: 'node node_modules/vite/bin/vite.js', cwd: root,
      env: { FRONTEND_PORT: '5174', BACKEND_PORT: '8001' }, url: 'http://127.0.0.1:5174', timeout: 40000,
      reuseExistingServer: false, gracefulShutdown: { signal: 'SIGTERM', timeout: 2000 } },
  ],
})
