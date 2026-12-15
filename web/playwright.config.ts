import { defineConfig } from '@playwright/test';
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';

const root = resolve(import.meta.dirname, '..');
const venv = resolve(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
const python = process.env.QUREVA_PYTHON ?? (existsSync(venv) ? venv : 'python');
const isolated = 'http://127.0.0.1:4174';

export default defineConfig({
  testDir: './e2e',
  workers: 1,
  // Never reuse a running developer API for tests that create accounts.
  webServer: [
    {
      command: '"' + python + '" tests/browser_api.py',
      cwd: root,
      url: 'http://127.0.0.1:8766/api/health',
      gracefulShutdown: { signal: 'SIGTERM', timeout: 5000 },
    },
    {
      command: 'npm run preview -- --port 4174',
      env: { QUREVA_API_TARGET: 'http://127.0.0.1:8766' },
      url: isolated,
    },
  ],
  use: {
    baseURL: process.env.QUREVA_WEB_URL ?? isolated,
    launchOptions: { executablePath: process.env.QUREVA_CHROMIUM || undefined },
  },
});
