/**
 * Playwright E2E config — runs against an ALREADY DEPLOYED stack
 * (default: production Live-URL). No webServer on purpose: local dev
 * stack and Tower deploys happen outside the test run.
 *
 * Env:
 *   E2E_BASE_URL       target base URL (default http://localhost:5174)
 *   E2E_ADMIN_EMAIL    login user (default admin@demo.local)
 *   E2E_ADMIN_PASSWORD login password (the setup project and the specs that
 *                      need an account skip without it)
 *   E2E_CHANNEL        chrome = every project in the installed Google Chrome
 *                      instead of Playwright's Chromium
 */
import { defineConfig, devices } from '@playwright/test';

const BASE_URL = process.env.E2E_BASE_URL ?? 'http://localhost:5174';
const CHANNEL = process.env.E2E_CHANNEL === 'chrome' ? 'chrome' : undefined;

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
  use: {
    baseURL: BASE_URL,
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
    launchOptions: { args: ['--mute-audio'] },
    channel: CHANNEL,
  },
  projects: [
    {
      // One real sign-in for the projects that only need a session, see the
      // dependencies below. The backend allows 5 logins/min per client - a
      // login inside every spec ran into 429. Playwright runs this project
      // only when one of those is in the run: the smoke never signs in, with
      // or without E2E_ADMIN_PASSWORD in the environment
      name: 'setup',
      testMatch: /auth\.setup\.ts/,
      retries: 0,
    },
    {
      // the smoke needs no account and starts signed out: what a newcomer sees
      name: 'desktop-smoke',
      testMatch: /smoke\.spec\.ts/,
      use: { ...devices['Desktop Chrome'] },
    },
    {
      // the same smoke on a phone (412 x 915)
      name: 'mobile-smoke',
      testMatch: /smoke\.spec\.ts/,
      use: { ...devices['Pixel 7'] },
    },
    {
      // the login form itself is under test here -> always starts signed out
      name: 'chromium-auth',
      testMatch: /auth\.spec\.ts/,
      use: { ...devices['Desktop Chrome'] },
    },
    {
      // journeys of the employee account
      name: 'chromium',
      testIgnore: [/auth\.spec\.ts/, /settings\.spec\.ts/, /smoke\.spec\.ts/, /visual\//],
      dependencies: ['setup'],
      use: { ...devices['Desktop Chrome'], storageState: './e2e/.auth/state.json' },
    },
    {
      // admin-only pages, signed in as the disposable admin account
      name: 'chromium-admin',
      testMatch: /settings\.spec\.ts/,
      dependencies: ['setup'],
      use: { ...devices['Desktop Chrome'], storageState: './e2e/.auth/admin-state.json' },
    },
  ],
});
