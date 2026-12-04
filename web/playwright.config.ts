import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  workers: 1,
  use: {
    baseURL: process.env.QUREVA_WEB_URL ?? 'http://127.0.0.1:5173',
    launchOptions: { executablePath: process.env.QUREVA_CHROMIUM || undefined },
  },
});
