/**
 * Global setup: sign in ONCE through the real login form and persist the
 * browser storage (tokens + user state) for every spec that only needs an
 * authenticated session. With E2E_SETTINGS_EMAIL/E2E_SETTINGS_PASSWORD a
 * second session (role admin) is stored for the settings page.
 *
 * Why: the backend allows 5 logins per minute and client. Signing in inside
 * each spec exceeded that budget and the suite failed with 429 - the rate
 * limit working exactly as intended in production. Two sign-ins here plus
 * the three of auth.spec.ts are exactly that budget.
 */
import { chromium } from '@playwright/test';
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { haveAdminPassword, haveSettingsAccount, loginThroughForm, SETTINGS_EMAIL, SETTINGS_PASSWORD } from './testSetup';

const here = dirname(fileURLToPath(import.meta.url));
export const AUTH_STATE = resolve(here, '.auth/state.json');
export const ADMIN_STATE = resolve(here, '.auth/admin-state.json');
const ABGEMELDET = JSON.stringify({ cookies: [], origins: [] });

export default async function globalSetup(): Promise<void> {
  mkdirSync(dirname(AUTH_STATE), { recursive: true });
  if (!haveAdminPassword()) {
    writeFileSync(AUTH_STATE, ABGEMELDET);
    writeFileSync(ADMIN_STATE, ABGEMELDET);
    return; // auth-gated specs skip on their own while smoke runs cleanly
  }

  const browser = await chromium.launch({ args: ['--mute-audio'] });
  try {
    const page = await browser.newPage({ baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:5174' });
    // the limit also applies to a second suite run within a minute
    await loginThroughForm(page);
    await page.context().storageState({ path: AUTH_STATE });

    if (haveSettingsAccount()) {
      const adminPage = await browser.newPage({ baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:5174' });
      await loginThroughForm(adminPage, SETTINGS_EMAIL, SETTINGS_PASSWORD, '/admin/login');
      await adminPage.context().storageState({ path: ADMIN_STATE });
    } else {
      // the project needs the file to start; its specs skip without the account
      writeFileSync(ADMIN_STATE, ABGEMELDET);
    }
  } finally {
    await browser.close();
  }
}
