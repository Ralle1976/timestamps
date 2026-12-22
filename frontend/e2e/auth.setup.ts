/**
 * Setup project: one real sign-in for every project that needs a session
 * (see `dependencies` in playwright.config.ts). The sessions are stored under
 * e2e/.auth/ (gitignored, they contain tokens).
 *
 * Why a project and not a global setup: the smoke needs no account. A run of
 * the smoke alone must not touch the login - neither the rate limit nor a
 * failing sign-in may stop it. Playwright runs this project only when a
 * project that depends on it has tests in the run.
 *
 * Why once: the backend allows 5 logins per minute and client. A login inside
 * every spec ran into 429. This sign-in and the three of auth.spec.ts are
 * that budget.
 */
import { test as setup, type Browser, type Page } from '@playwright/test';
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  haveAdminPassword,
  haveSettingsAccount,
  loginThroughForm,
  SETTINGS_EMAIL,
  SETTINGS_PASSWORD,
} from './testSetup';

const here = dirname(fileURLToPath(import.meta.url));
const AUTH_STATE = resolve(here, '.auth/state.json');
const ADMIN_STATE = resolve(here, '.auth/admin-state.json');
const SIGNED_OUT = JSON.stringify({ cookies: [], origins: [] });

/** A context of its own: signed in already, /admin/login would send the page away. */
async function storeSession(
  browser: Browser,
  baseURL: string | undefined,
  file: string,
  signIn: (page: Page) => Promise<void>,
) {
  const context = await browser.newContext({ baseURL });
  await signIn(await context.newPage());
  await context.storageState({ path: file });
  await context.close();
}

setup('anmelden und die Sitzung speichern', async ({ browser, baseURL }) => {
  mkdirSync(dirname(AUTH_STATE), { recursive: true });
  if (!haveAdminPassword()) {
    // the specs that need an account skip on their own
    writeFileSync(AUTH_STATE, SIGNED_OUT);
    writeFileSync(ADMIN_STATE, SIGNED_OUT);
    return;
  }
  await storeSession(browser, baseURL, AUTH_STATE, (page) => loginThroughForm(page));
  if (haveSettingsAccount()) {
    await storeSession(browser, baseURL, ADMIN_STATE, (page) =>
      loginThroughForm(page, SETTINGS_EMAIL, SETTINGS_PASSWORD, '/admin/login'),
    );
  } else {
    // the project needs the file to start; its specs skip without the account
    writeFileSync(ADMIN_STATE, SIGNED_OUT);
  }
});
