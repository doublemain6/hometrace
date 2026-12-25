import { defineConfig, devices } from '@playwright/test'
import { fileURLToPath } from 'node:url'
import path from 'node:path'

const backend = fileURLToPath(new URL('../backend/', import.meta.url))
const python = process.env.HOMETRACE_PYTHON || path.join(backend, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')

export default defineConfig({
  testDir: './tests',
  fullyParallel: false,
  workers: 1,
  timeout: 30000,
  expect: { timeout: 10000 },
  reporter: 'list',
  use: { baseURL: 'http://127.0.0.1:5174', trace: 'retain-on-failure', screenshot: 'only-on-failure' },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'], channel: 'chrome', viewport: { width: 1365, height: 900 } } },
    { name: 'mobile', use: { ...devices['Desktop Chrome'], channel: 'chrome', viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } },
  ],
  webServer: [
    {
      command: `"${python}" -m uvicorn app.main:app --host 127.0.0.1 --port 8001`,
      cwd: backend,
      url: 'http://127.0.0.1:8001/health',
      reuseExistingServer: false,
      env: { DATABASE_URL: process.env.E2E_DATABASE_URL || 'postgresql+psycopg2://invalid:invalid@127.0.0.1:1/required_e2e_database',
        SEED_DEMO: 'false', MOCK_AI: process.env.E2E_REAL_EMBEDDINGS === 'true' ? 'false' : 'true', ALLOW_DEV_TOKEN: 'false', LLM_PROVIDER: 'disabled', JWT_SECRET_FILE: 'local-data/e2e-jwt-secret',
        PHOTO_DIRECTORY: 'local-data/e2e-photos', VISION_PROVIDER: 'manual', PYTHONIOENCODING: 'utf-8' },
    },
    { command: 'npm run dev -- --port 5174 --strictPort', url: 'http://127.0.0.1:5174', reuseExistingServer: false,
      env: { HOMETRACE_API_TARGET: 'http://127.0.0.1:8001' } },
  ],
})
