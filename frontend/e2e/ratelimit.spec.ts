/**
 * Rate limit UX: after too many failed sign-ins the backend answers 429.
 * The form must explain that in plain words - it used to show the raw axios
 * text "Request failed with status code 429" (found by the first browser run).
 * Selectors: src/components/auth/LoginForm.tsx (role=alert).
 *
 * Runs after auth.spec.ts (alphabetical order) because it exhausts the login
 * budget for this client; the later specs reuse the stored session.
 */
import { test, expect } from '@playwright/test';
import { ADMIN_EMAIL, haveAdminPassword } from './testSetup';

test.skip(!haveAdminPassword(), 'E2E_ADMIN_PASSWORD is not set');

test.describe('Rate Limit', () => {
  test.slow();
  test('zu viele Anmeldeversuche zeigen einen verstaendlichen Hinweis', async ({ page }) => {
    await page.goto('/login');
    const alert = page.getByRole('alert');

    let text = '';
    for (let attempt = 1; attempt <= 8; attempt += 1) {
      await page.getByLabel('E-Mail').fill(ADMIN_EMAIL);
      await page.getByLabel('Passwort').fill('e2e-definitely-wrong-password');
      await Promise.all([
        page.waitForResponse((res) => res.url().includes('/auth/login')),
        page.getByRole('button', { name: 'Anmelden', exact: true }).click(),
      ]);
      await expect(alert).toBeVisible();
      await expect(page.getByLabel('E-Mail')).toBeEnabled();
      text = (await alert.textContent()) ?? '';
      if (/Zu viele Anfragen/i.test(text)) break;
    }

    expect(text).toMatch(/Zu viele Anfragen/i);
    expect(text).toMatch(/Sekunden/);
    expect(text).not.toMatch(/status code/i);
    await expect(page).toHaveURL(/\/login$/);
  });
});
