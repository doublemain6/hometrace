import { defineConfig } from '@playwright/test'
import { fileURLToPath } from 'node:url'
import path from 'node:path'

const backend = fileURLToPath(new URL('../backend/', import.meta.url))
const python = process.env.HOMETRACE_PYTHON || path.join(backend, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')

export default defineConfig({
  testDir: './e2e', workers: 1, timeout: 60000, reporter: 'list', expect: { timeout: 12000 },
  use: { baseURL: 'http://127.0.0.1:5184', channel: 'chrome', viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true,
    trace: 'retain-on-failure', screenshot: 'only-on-failure' },
  webServer: [
    { command: `"${python}" -m uvicorn app.main:app --host 127.0.0.1 --port 8003`, cwd: backend, url: 'http://127.0.0.1:8003/health', reuseExistingServer: false,
      env: { DATABASE_URL: process.env.E2E_DATABASE_URL || 'postgresql+psycopg2://invalid:invalid@127.0.0.1:1/required_e2e_database', SEED_DEMO: 'false', MOCK_AI: process.env.E2E_REAL_EMBEDDINGS === 'true' ? 'false' : 'true', ALLOW_DEV_TOKEN: 'false', LLM_PROVIDER: 'disabled',
        VISION_PROVIDER: 'manual', JWT_SECRET_FILE: 'local-data/mobile-e2e-jwt-secret', PHOTO_DIRECTORY: 'local-data/mobile-e2e-photos', PYTHONIOENCODING: 'utf-8' } },
    { command: 'npm run dev:h5 -- --port 5184 --strictPort', url: 'http://127.0.0.1:5184', reuseExistingServer: false,
      env: { HOMETRACE_API_TARGET: 'http://127.0.0.1:8003' } },
  ],
})
