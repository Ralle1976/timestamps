/**
 * Playwright E2E config — runs against an ALREADY DEPLOYED stack
 * (default: production Live-URL). No webServer on purpose: local dev
 * stack and Tower deploys happen outside the test run.
 *
 * Env:
 *   E2E_BASE_URL       target base URL (default http://localhost:5174)
 *   E2E_ADMIN_EMAIL    login user (default admin@demo.local)
 *   E2E_ADMIN_PASSWORD login password (REQUIRED — specs skip without it)
 */
import { defineConfig, devices } from '@playwright/test';

const BASE_URL = process.env.E2E_BASE_URL ?? 'http://localhost:5174';

export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  expect: { timeout: 5_000 },
  // Sequential on purpose: all specs share one backend test account, and the
  // clock state (kommen/gehen) is global per user — parallel runs would race.
  fullyParallel: false,
  workers: 1,
  retries: 1,
  reporter: [['list'], ['html', { open: 'never', outputFolder: 'playwright-report' }]],
  outputDir: 'test-results/',
  // One real sign-in for all specs that only need a session. The backend
  // allows 5 logins/min per client - a login inside every spec ran into 429.
  globalSetup: './e2e/global-setup.ts',
  use: {
    baseURL: BASE_URL,
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
    launchOptions: { args: ['--mute-audio'] },
  },
  projects: [
    {
      // the login form itself is under test here -> always starts signed out
      name: 'chromium-auth',
      testMatch: /auth\.spec\.ts/,
      use: { ...devices['Desktop Chrome'] },
    },
    {
      // journeys of the employee account
      name: 'chromium',
      testIgnore: [/auth\.spec\.ts/, /settings\.spec\.ts/, /visual\//],
      use: { ...devices['Desktop Chrome'], storageState: './e2e/.auth/state.json' },
    },
    {
      // admin-only pages, signed in as the disposable admin account
      name: 'chromium-admin',
      testMatch: /settings\.spec\.ts/,
      use: { ...devices['Desktop Chrome'], storageState: './e2e/.auth/admin-state.json' },
    },
  ],
});
