/**
 * Smoke: deployed Live-URL is up, /health answers 200 (frontend nginx
 * serves it statically — see nginx.conf), login page renders.
 * Title verified against frontend/index.html ("TimeStamps - Zeiterfassung").
 */
import { test, expect } from '@playwright/test';

test.describe('Smoke (deployter Stack)', () => {
  test('Live-URL laedt mit TimeStamps-Titel', async ({ page }) => {
    const response = await page.goto('/');
    expect(response?.status()).toBeLessThan(400);
    await expect(page).toHaveTitle(/TimeStamps/);
  });

  test('/health antwortet mit 200', async ({ request }) => {
    const response = await request.get('/health');
    expect(response.status()).toBe(200);
  });

  test('Login-Seite ist sichtbar', async ({ page }) => {
    await page.goto('/login');
    await expect(page.getByRole('heading', { name: 'TimeStamps Login' })).toBeVisible();
    await expect(page.getByLabel('E-Mail')).toBeVisible();
    await expect(page.getByLabel('Passwort')).toBeVisible();
  });

  test('Design ist geladen (Stylesheet verarbeitet)', async ({ page }) => {
    // the app was deployed without its design once: the stylesheet was a
    // 545 byte unprocessed copy of the source and every text check passed
    await page.goto('/login');
    const rules = await page.evaluate(() =>
      Array.from(document.styleSheets).reduce((count, sheet) => {
        try {
          return count + sheet.cssRules.length;
        } catch {
          return count;
        }
      }, 0),
    );
    expect(rules).toBeGreaterThan(100);
    await expect(page.getByRole('button', { name: 'Anmelden', exact: true })).toHaveCSS('border-radius', '6px');
  });
});
