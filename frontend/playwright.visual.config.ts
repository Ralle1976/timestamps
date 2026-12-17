/**
 * Playwright-Konfiguration fuer den lokalen Visual-Proof (MS3 + MS5).
 */
import { defineConfig, devices } from '@playwright/test';

// VISUAL_PORT erlaubt mehrere parallele Visual-Laeufe (je Umsetzer ein Port),
// weil webServer sonst immer 5199 belegt. Port-spezifisches VITE_CACHE_DIR +
// --bypass-lock verhindern dabei den Vite-8-command-lock und Cache-Kollisionen.
const PORT = process.env.VISUAL_PORT ?? '5199';
const BASE_URL =
  process.env.E2E_VISUAL_BASE ?? process.env.VISUAL_BASE_URL ?? `http://127.0.0.1:${PORT}`;
const CACHE_DIR = process.env.VITE_CACHE_DIR ?? `node_modules/.vite-visual-${PORT}`;
const SERVER_CMD =
  process.env.VISUAL_SERVER === 'preview'
    ? `npm run preview -- --port ${PORT} --strictPort --bypass-lock`
    : `npm run dev -- --port ${PORT} --strictPort --bypass-lock`;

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
    command: SERVER_CMD,
    url: BASE_URL,
    reuseExistingServer: true,
    timeout: 120_000,
    env: {
      ...process.env,
      VITE_CACHE_DIR: CACHE_DIR,
    },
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
