/**
 * Shared E2E test setup: env-based credentials + sign-in helpers.
 * Selectors verified against src/components/auth/LoginForm.tsx and
 * src/pages/DashboardPage.tsx (labels #email/#password, button "Anmelden",
 * dashboard heading "Willkommen, ...").
 */
import { expect, type Page } from '@playwright/test';

/** Test account (scripts/e2e_user.py, tenant demo). Never hardcode the password. */
export const ADMIN_EMAIL = process.env.E2E_ADMIN_EMAIL ?? 'admin@demo.local';
export const ADMIN_PASSWORD = process.env.E2E_ADMIN_PASSWORD ?? '';
/** Second disposable account with the role admin, for the settings page. */
export const SETTINGS_EMAIL = process.env.E2E_SETTINGS_EMAIL ?? '';
export const SETTINGS_PASSWORD = process.env.E2E_SETTINGS_PASSWORD ?? '';

export function haveAdminPassword(): boolean {
  return ADMIN_PASSWORD.length > 0;
}

export function haveSettingsAccount(): boolean {
  return SETTINGS_EMAIL.length > 0 && SETTINGS_PASSWORD.length > 0;
}

/** Fill the login form on /login and submit; resolves on the dashboard. */
export async function signInThroughForm(
  page: Page,
  email: string = ADMIN_EMAIL,
  password: string = ADMIN_PASSWORD,
  loginPath: string = '/login',
): Promise<void> {
  await page.getByLabel('E-Mail').fill(email);
  await page.getByLabel('Passwort').fill(password);
  await page.getByRole('button', { name: 'Anmelden', exact: true }).click();
  if (loginPath === '/admin/login') {
    await expect(page).toHaveURL(/\/(cockpit|dashboard)$/, { timeout: 10_000 });
    await expect(page.getByRole('button', { name: 'Abmelden' })).toBeVisible();
  } else {
    await expect(page).toHaveURL(/\/dashboard$/, { timeout: 10_000 });
    await expect(page.getByRole('heading', { name: /Willkommen/ })).toBeVisible();
  }
}

/**
 * Real login through the form - used where the form itself is under test.
 * Knows about the login rate limit (5/min per client): if the limit is hit,
 * waits for the window to pass and tries once more.
 */
export async function loginThroughForm(
  page: Page,
  email: string = ADMIN_EMAIL,
  password: string = ADMIN_PASSWORD,
  loginPath: string = '/login',
): Promise<void> {
  await page.goto(loginPath);
  try {
    await signInThroughForm(page, email, password, loginPath);
    return;
  } catch (error) {
    const alertText = await page.getByRole('alert').textContent().catch(() => '');
    if (!alertText || !/429|Zu viele Anfragen/i.test(alertText)) throw error;
    await page.waitForTimeout(62_000);
    await page.goto(loginPath);
    await signInThroughForm(page, email, password, loginPath);
  }
}

/**
 * Make sure the session is authenticated and land on the dashboard.
 * With the storage state of the setup project (auth.setup.ts) this needs no
 * request; only when that state is missing or expired the form is used.
 */
export async function loginAsAdmin(page: Page): Promise<void> {
  await page.goto('/dashboard');
  if (page.url().includes('/login')) {
    await loginThroughForm(page);
    return;
  }
  await expect(page.getByRole('heading', { name: /Willkommen/ })).toBeVisible();
}
