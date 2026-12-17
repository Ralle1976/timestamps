/**
 * Visual-Proof & Regression fuer die 404-Seite (QA #27).
 *
 * Prueft abgemeldet (inkl. Demo-Hinweis) und angemeldet (MainLayout),
 * jeweils im Light- und Dark-Mode auf Desktop (1440x900) und Mobil (iPhone 13 / 390x844),
 * inkl. Overflow- und Konsolenfehler-Pruefung.
 */
import { expect, test, type Page, type TestInfo } from '@playwright/test';
import path from 'node:path';

const SHOT_DIR = process.env.VISUAL_SHOT_DIR || path.join(process.cwd(), 'test-results', 'visual');

const ADMIN_USER = {
  id: '11111111-1111-1111-1111-111111111111',
  email: 'admin@demo.local',
  vorname: 'Admin',
  nachname: 'Demo',
  rolle: 'admin',
  tenant_id: '22222222-2222-2222-2222-222222222222',
  erfasst_eigene_zeit: false,
};

function shotPath(testInfo: TestInfo, name: string): string {
  const prefix = testInfo.project.name === 'desktop' ? 'desktop' : 'iphone13';
  return path.join(SHOT_DIR, `${prefix}-${name}.png`);
}

function trackPageErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on('pageerror', (err) => errors.push(`pageerror: ${err.message}`));
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      errors.push(`console.error: ${msg.text()}`);
    }
  });
  return errors;
}

async function assertNoHorizontalOverflow(page: Page): Promise<void> {
  const overflow = await page.evaluate(() => {
    return document.documentElement.scrollWidth > window.innerWidth;
  });
  expect(overflow).toBe(false);
}

test('404 abgemeldet mit Demo-Hinweis (Light & Dark)', async ({ page }, testInfo) => {
  if (testInfo.project.name !== 'desktop') {
    await page.setViewportSize({ width: 390, height: 844 });
  }
  const errors = trackPageErrors(page);

  await page.route('**/api/v1/**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{}' })
  );
  await page.route('**/api/v1/auth/demo-status', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        demo_mode: true,
        reset_interval: '60 Min. (private Sandbox)',
        shared_tenant_name: 'Mustermann Bau GmbH',
      }),
    })
  );

  await page.addInitScript(() => {
    localStorage.setItem('timestamps_color_mode', 'light');
  });

  await page.goto('/gibt-es-nicht-qa27');

  await expect(page.getByTestId('not-found-page')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Seite nicht gefunden' })).toBeVisible();
  await expect(page.getByTestId('not-found-demo-hint')).toBeVisible();
  await expect(page.getByTestId('not-found-login-link')).toHaveAttribute('href', '/login');
  await expect(page.getByTestId('not-found-landing-link')).toHaveAttribute('href', '/landing');
  await expect(page.getByTestId('not-found-back-button')).toBeVisible();
  await assertNoHorizontalOverflow(page);
  await page.screenshot({ path: shotPath(testInfo, '404-guest-light'), fullPage: true });

  await page.getByTestId('color-mode-toggle').click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await assertNoHorizontalOverflow(page);
  await page.screenshot({ path: shotPath(testInfo, '404-guest-dark'), fullPage: true });

  expect(errors).toEqual([]);
});

test('404 angemeldet im MainLayout (Light & Dark)', async ({ page }, testInfo) => {
  if (testInfo.project.name !== 'desktop') {
    await page.setViewportSize({ width: 390, height: 844 });
  }
  const errors = trackPageErrors(page);

  await page.addInitScript((user) => {
    localStorage.setItem('timestamps_access_token', 'visual-token');
    localStorage.setItem('timestamps_refresh_token', 'visual-refresh');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 })
    );
    localStorage.setItem('timestamps_color_mode', 'light');
  }, ADMIN_USER);

  await page.route('**/api/v1/**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(ADMIN_USER) })
  );
  await page.route('**/api/v1/auth/demo-status', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ demo_mode: false, reset_interval: null }),
    })
  );
  await page.route('**/api/v1/branding*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ theme_preset: 'bau_orange', ui_variant: 'werkbank_klar' }),
    })
  );
  await page.route('**/api/v1/branchen/einstellungen', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ preset: 'bau_handwerk', flags: {}, ueberschrieben: {}, auswahl_offen: false }),
    })
  );
  await page.route('**/api/v1/hinweise/zaehler*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ungelesen: 0 }) })
  );
  await page.route('**/api/v1/hinweise?*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
  await page.route('**/api/v1/notifications**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
  await page.route('**/api/v1/zeiterfassung/server-zeit', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        server_utc: '2026-12-17T01:00:00Z',
        zeitzone: 'Europe/Berlin',
        lokale_zeit: '2026-12-17T02:00:00+01:00',
        wochentag: 'Donnerstag',
        sommerzeit: false,
        zeitzonen_kuerzel: 'MEZ',
        jahreszeit_label: 'Winterzeit (MEZ, UTC+1)',
        utc_offset_minuten: 60,
        zeitquelle_modus: 'system_ntp',
        zeitserver: 'ptbtime1.ptb.de',
        abgleich_ok: true,
      }),
    })
  );

  await page.goto('/veralteter-link-qa27');

  await expect(page.getByTestId('not-found-page')).toBeVisible();
  await expect(page.locator('#hauptinhalt')).toBeVisible();
  await expect(page.getByTestId('not-found-home-link')).toHaveAttribute('href', '/cockpit');
  await expect(page.getByTestId('not-found-help-link')).toHaveAttribute('href', '/hilfe');
  await assertNoHorizontalOverflow(page);
  await page.screenshot({ path: shotPath(testInfo, '404-auth-light'), fullPage: true });

  await page.getByTestId('color-mode-toggle').click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await assertNoHorizontalOverflow(page);
  await page.screenshot({ path: shotPath(testInfo, '404-auth-dark'), fullPage: true });

  expect(errors).toEqual([]);
});
