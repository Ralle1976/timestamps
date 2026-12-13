/**
 * Playwright-Konfiguration fuer den lokalen Visual-Proof (MS3 + MS5).
 */
import { defineConfig, devices } from '@playwright/test';

// VISUAL_PORT erlaubt mehrere parallele Visual-Laeufe (je Umsetzer ein Port),
// weil webServer sonst immer 5199 belegt und reuseExistingServer zuschnappt.
const PORT = process.env.VISUAL_PORT ?? '5199';
const BASE_URL =
  process.env.E2E_VISUAL_BASE ?? process.env.VISUAL_BASE_URL ?? `http://127.0.0.1:${PORT}`;

export default defineConfig({
  testDir: '.',
  testMatch: ['e2e-visual/**/*.spec.ts', 'e2e/visual/**/*.spec.ts'],
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [['list']],
  outputDir: './test-results/visual',
  use: {
    baseURL: BASE_URL,
    serviceWorkers: 'block',
    trace: 'retain-on-failure',
    screenshot: 'off',
    launchOptions: { args: ['--mute-audio'] },
  },
  webServer: {
    command: `npm run dev -- --port ${PORT} --strictPort`,
    url: BASE_URL,
    reuseExistingServer: true,
    timeout: 120_000,
  },
  projects: [
    {
      name: 'desktop',
      use: { ...devices['Desktop Chrome'], viewport: { width: 1440, height: 900 } },
    },
    {
      name: 'mobil',
      use: { ...devices['Pixel 7'] },
    },
  ],
});
