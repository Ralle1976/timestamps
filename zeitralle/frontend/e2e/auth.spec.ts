/**
 * Auth journey: login (valid + invalid), logout, protected-route redirect.
 * Selectors: src/components/auth/LoginForm.tsx (#email, #password,
 * button "Anmelden", role=alert), src/layouts/Header.tsx ("Abmelden").
 * 401 detail text verified against backend app/routers/auth.py.
 */
import { test, expect } from '@playwright/test';
import { ADMIN_EMAIL, haveAdminPassword, loginThroughForm } from './testSetup';

test.skip(!haveAdminPassword(), 'E2E_ADMIN_PASSWORD is not set');
// the sign-in helper may wait a minute for the rate limit window to pass
test.slow();

test.describe('Auth', () => {
  test('gueltiger Login fuehrt zum Dashboard', async ({ page }) => {
    await loginThroughForm(page);
    await expect(page.getByRole('button', { name: 'Abmelden' })).toBeVisible();
  });

  test('falsches Passwort zeigt Fehler und bleibt auf /login', async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('E-Mail').fill(ADMIN_EMAIL);
    await page.getByLabel('Passwort').fill('e2e-definitely-wrong-password');
    await page.getByRole('button', { name: 'Anmelden', exact: true }).click();

    const alert = page.getByRole('alert');
    await expect(alert).toBeVisible();
    await expect(alert).toContainText('Invalid email or password');
    await expect(page).toHaveURL(/\/login$/);
  });

  test('Logout meldet ab und schuetzt Dashboard', async ({ page }) => {
    await loginThroughForm(page);
    await page.getByRole('button', { name: 'Abmelden' }).click();
    await expect(page).toHaveURL(/\/login$/);
    await expect(page.getByRole('button', { name: 'Anmelden', exact: true })).toBeVisible();

    // After logout the tokens are gone -> ProtectedRoute bounces to /login
    await page.goto('/dashboard');
    await expect(page).toHaveURL(/\/login$/);
  });
});
