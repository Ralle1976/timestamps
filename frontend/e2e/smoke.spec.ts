/**
 * Smoke: the stack is up and the login page is there as a newcomer sees it.
 * Runs signed out and without a test account, on desktop and on a Pixel 7
 * (projects desktop-smoke and mobile-smoke in playwright.config.ts). Title
 * verified against frontend/index.html ("TimeStamps - Zeiterfassung").
 */
import { test, expect, type Page } from '@playwright/test';

// rounded-md of every UI variant: what uiVariants.css sets, and the Tailwind
// default where a variant has no rule of its own. rem follows the root font
// size, px does not (kontrast_barrierefrei sets the root to 17px)
const ROUNDED_MD: Record<string, { rem: number } | { px: number }> = {
  werkbank_klar: { rem: 0.375 },
  saas_modern: { rem: 0.625 },
  leitstand_kompakt: { rem: 0.25 },
  kontrast_barrierefrei: { px: 6 },
  brushed_graphite: { rem: 0.375 },
};

/** The "Anmelden" button's radius in px under a UI variant (switched on through
 * the attribute its CSS reads), and the root font size the rem ones scale with. */
async function radiusUnder(page: Page, variant: string) {
  await page.evaluate((name) => document.documentElement.setAttribute('data-ui-variant', name), variant);
  const button = page.getByRole('button', { name: 'Anmelden', exact: true });
  return {
    rootPx: await page.evaluate(() => parseFloat(getComputedStyle(document.documentElement).fontSize)),
    radius: parseFloat(await button.evaluate((el) => getComputedStyle(el).borderRadius)),
  };
}

/** The table's rounded-md in px. */
function expectedRadius(variant: string, rootPx: number): number {
  const spec = ROUNDED_MD[variant];
  return 'rem' in spec ? spec.rem * rootPx : spec.px;
}

test.describe('Smoke (deployter Stack)', () => {
  test('Live-URL laedt mit TimeStamps-Titel', async ({ page }) => {
    const response = await page.goto('/');
    expect(response?.status()).toBeLessThan(400);
    await expect(page).toHaveTitle(/TimeStamps/);
  });

  test('/health antwortet mit 200 und keiner Seite', async ({ request }) => {
    // the web host answers it on its own: the frontend nginx statically, the
    // vhost and the Caddy route it to the backend. A 200 alone says nothing -
    // the SPA fallback serves index.html for any path
    const response = await request.get('/health');
    expect(response.status()).toBe(200);
    expect(response.headers()['content-type']).not.toContain('text/html');
  });

  test('Backend antwortet unter /api', async ({ request }) => {
    // the build calls the backend on its own origin under /api/v1: nginx vhost,
    // Caddy and vite preview route the prefix there. /api/health is the
    // backend's public health point under the same prefix
    const health = await request.get('/api/health');
    expect(health.status()).toBe(200);
    expect(await health.json()).toMatchObject({ status: 'ok' });
    // an app route without a session: refused by the backend, not answered
    // with the page by the SPA fallback
    const me = await request.get('/api/v1/auth/me');
    expect(me.status()).toBe(401);
    expect(me.headers()['content-type']).toContain('application/json');
  });

  test('Login-Seite ist sichtbar', async ({ page }, testInfo) => {
    await page.goto('/login');
    await expect(page.getByRole('heading', { name: 'TimeStamps Login' })).toBeVisible();
    await expect(page.getByLabel('E-Mail')).toBeVisible();
    await expect(page.getByLabel('Passwort')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Anmelden', exact: true })).toBeVisible();
    // the picture of this run, per project: on disk and in the HTML report
    const picture = testInfo.outputPath('login-page.png');
    await page.screenshot({ path: picture, fullPage: true });
    await testInfo.attach('login-page', { path: picture, contentType: 'image/png' });
  });

  test('Login-Seite hat keinen seitlichen ueberlauf', async ({ page }) => {
    await page.goto('/login');
    await expect(page.getByRole('button', { name: 'Anmelden', exact: true })).toBeVisible();
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow).toBeLessThanOrEqual(1);
  });

  test('Design ist geladen (Stylesheet verarbeitet)', async ({ page }, testInfo) => {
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

    // signed out the page always shows saas_modern: the branding of a tenant
    // arrives with the login. The radius comes from the table, not from a
    // probe that reads the same stylesheet as the button
    const variant = (await page.locator('html').getAttribute('data-ui-variant')) ?? '';
    expect(ROUNDED_MD[variant], `UI variant "${variant}" is not in the table`).toBeDefined();
    const { rootPx, radius } = await radiusUnder(page, variant);
    expect(radius).toBeCloseTo(expectedRadius(variant, rootPx), 0);
    testInfo.annotations.push({ type: 'ui-variant', description: `${variant}: rounded-md ${radius}px` });
  });

  test('Radius folgt der UI-Variante', async ({ page }, testInfo) => {
    // #258: the smoke once expected 6px, the Tailwind default - wrong in the
    // default design (10px) and in two other variants. Only saas_modern is
    // shown signed out, so the others are switched on here the way their CSS
    // reads them. This proves the stylesheet; the switching in the app is the
    // ThemeProvider's
    await page.goto('/login');
    await expect(page.getByRole('button', { name: 'Anmelden', exact: true })).toBeVisible();
    const measured: string[] = [];
    for (const variant of Object.keys(ROUNDED_MD)) {
      const { rootPx, radius } = await radiusUnder(page, variant);
      expect(radius, `rounded-md under ${variant}`).toBeCloseTo(expectedRadius(variant, rootPx), 0);
      measured.push(`${variant} ${radius}px`);
    }
    testInfo.annotations.push({ type: 'ui-variants', description: measured.join(', ') });
  });
});
