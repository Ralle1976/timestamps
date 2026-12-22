/**
 * Visual-Proof & E2E-Regression für #293, #298 und #301.
 *
 * - #293: "Zugriff verweigert" erscheint innerhalb von MainLayout (Kopfleiste,
 *   Navigation, Abmelden erreichbar) und ohne rohen Pfad "(/cockpit)".
 * - #298: API-Ausfall (connectionrefused / HTTP 500) meldet nicht ab, behält
 *   Tokens und erholt sich nach Wiederanbindung.
 * - #301: Im Demo-Modus beim ersten Admin-Login öffnen Branchen-Dialog und
 *   geführte Tour nacheinander statt gleichzeitig (auch bei verzögertem Laden
 *   und nach Escape).
 */
import { expect, test, type Page, type TestInfo } from '@playwright/test';
import path from 'node:path';
import { KPI, MATRIX, MITARBEITER_OPTIONEN } from '../../e2e-visual/ms11-fixtures';

const SHOT_DIR = process.env.VISUAL_SHOT_DIR || path.join(process.cwd(), 'test-results', 'visual-293-301');

const ADMIN_USER = {
  id: '11111111-1111-1111-1111-111111111111',
  email: 'admin@demo.local',
  vorname: 'Admin',
  nachname: 'Demo',
  rolle: 'admin',
  tenant_id: '22222222-2222-2222-2222-222222222222',
  erfasst_eigene_zeit: false,
};

const EMPLOYEE_USER = {
  id: '33333333-3333-3333-3333-333333333333',
  email: 'ma@demo.local',
  vorname: 'Max',
  nachname: 'Mustermann',
  rolle: 'mitarbeiter',
  tenant_id: '22222222-2222-2222-2222-222222222222',
  erfasst_eigene_zeit: true,
};

const PRESET_KATALOG = {
  presets: [
    {
      id: 'bau_handwerk',
      name: 'Bau & Handwerk',
      beschreibung: 'Kolonnen, Aufträge, Bauakte und GAEB.',
      flags: { kolonnen: true, auftragsbuchung: true },
    },
    {
      id: 'gastro_pflege',
      name: 'Gastro & Pflege',
      beschreibung: 'Schichtplan, Zuschläge und Pausenautomatik.',
      flags: { schichtplan: true },
    },
  ],
  module: [
    { id: 'kolonnen', label: 'Kolonnen' },
    { id: 'auftragsbuchung', label: 'Aufträge' },
    { id: 'schichtplan', label: 'Schichtplan' },
  ],
};

function shotPath(testInfo: TestInfo, name: string): string {
  const prefix = testInfo.project.name === 'desktop' ? 'desktop' : 'mobil';
  return path.join(SHOT_DIR, `${prefix}-${name}.png`);
}

function trackErrors(page: Page): string[] {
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
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth + 1
  );
  expect(overflow).toBe(false);
}

async function mockBaseApi(
  page: Page,
  user: typeof ADMIN_USER | typeof EMPLOYEE_USER,
  opts?: { demoMode?: boolean; auswahlOffen?: boolean; delayMs?: number }
) {
  const demoMode = opts?.demoMode ?? false;
  const auswahlOffen = opts?.auswahlOffen ?? false;
  const delayMs = opts?.delayMs ?? 0;

  await page.route('**/api/v1/**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(user) })
  );
  await page.route('**/api/v1/auth/demo-status', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        demo_mode: demoMode,
        reset_interval: demoMode ? '60 Min. (private Sandbox)' : null,
        shared_tenant_name: demoMode ? 'Mustermann Bau GmbH' : null,
      }),
    })
  );
  await page.route('**/api/v1/branding*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ theme_preset: 'bau_orange', ui_variant: 'werkbank_klar' }),
    })
  );
  await page.route('**/api/v1/branchen/einstellungen', async (route) => {
    if (delayMs > 0) await page.waitForTimeout(delayMs);
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        preset: 'bau_handwerk',
        flags: {},
        ueberschrieben: {},
        auswahl_offen: auswahlOffen,
      }),
    });
  });
  await page.route('**/api/v1/branchen/presets', async (route) => {
    if (delayMs > 0) await page.waitForTimeout(delayMs);
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(PRESET_KATALOG),
    });
  });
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
        server_utc: '2026-12-19T18:00:00Z',
        zeitzone: 'Europe/Berlin',
        lokale_zeit: '2026-12-19T19:00:00+01:00',
        wochentag: 'Samstag',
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
  await page.route('**/api/v1/dashboard**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({}) })
  );
  await page.route('**/api/v1/cockpit/kpi**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(KPI) })
  );
  await page.route('**/api/v1/kalender/matrix**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(MATRIX) })
  );
  await page.route('**/api/v1/kalender/mitarbeiter**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(MITARBEITER_OPTIONEN) })
  );
}

async function seedSession(page: Page, user: typeof ADMIN_USER | typeof EMPLOYEE_USER) {
  await page.addInitScript((u) => {
    localStorage.setItem('timestamps_access_token', 'visual-token');
    localStorage.setItem('timestamps_refresh_token', 'visual-refresh');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 })
    );
    localStorage.setItem('timestamps_color_mode', 'light');
  }, user);
}

test('#293 Zugriff verweigert innerhalb von MainLayout mit Abmelden und ohne rohen Pfad', async ({ page }, testInfo) => {
  const errors = trackErrors(page);
  await seedSession(page, ADMIN_USER);
  await mockBaseApi(page, ADMIN_USER);

  await page.goto('/dashboard');
  await expect(page.getByRole('heading', { name: 'Zugriff verweigert' })).toBeVisible();
  await expect(page.locator('header')).toBeVisible();
  await expect(page.locator('#hauptinhalt')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Abmelden' })).toBeVisible();

  const backLink = page.getByRole('link', { name: 'Zur Leitstelle' });
  await expect(backLink).toBeVisible();
  await expect(backLink).toHaveAttribute('href', '/cockpit');
  await expect(page.locator('#hauptinhalt')).not.toContainText('(/cockpit)');
  await assertNoHorizontalOverflow(page);
  await page.screenshot({ path: shotPath(testInfo, '293-admin-dashboard-denied'), fullPage: true });

  // Auch Mitarbeiter auf /cockpit behält Header, Navigation und Abmelden
  await seedSession(page, EMPLOYEE_USER);
  await mockBaseApi(page, EMPLOYEE_USER);
  await page.goto('/cockpit');
  await expect(page.getByRole('heading', { name: 'Zugriff verweigert' })).toBeVisible();
  await expect(page.locator('header')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Abmelden' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Zurück zu meinem Bereich' })).toBeVisible();
  await assertNoHorizontalOverflow(page);
  await page.screenshot({ path: shotPath(testInfo, '293-employee-cockpit-denied'), fullPage: true });

  expect(errors).toEqual([]);
});

test('#298 Kurzer API-Ausfall (Netzwerk & 500) meldet nicht ab und erholt sich', async ({ page }) => {
  await seedSession(page, EMPLOYEE_USER);

  // 1) connectionrefused
  await page.route('**/api/v1/**', (route) => route.abort('connectionrefused'));
  await page.goto('/urlaubskonto');
  await expect(page.getByTestId('sitzungspruefung-hinweis')).toBeVisible();
  expect(page.url()).not.toContain('/login');
  expect(await page.evaluate(() => Boolean(localStorage.getItem('timestamps_access_token')))).toBe(true);
  expect(await page.evaluate(() => Boolean(localStorage.getItem('timestamps_refresh_token')))).toBe(true);

  // 2) HTTP 500
  await page.unroute('**/api/v1/**');
  await page.route('**/api/v1/**', (route) =>
    route.fulfill({ status: 500, contentType: 'application/json', body: JSON.stringify({ detail: 'Internal Server Error' }) })
  );
  await page.goto('/urlaubskonto');
  await expect(page.getByTestId('sitzungspruefung-hinweis')).toBeVisible();
  expect(page.url()).not.toContain('/login');
  expect(await page.evaluate(() => Boolean(localStorage.getItem('timestamps_access_token')))).toBe(true);

  // 3) API wieder erreichbar -> /dashboard öffnet ohne erneuten Login
  await page.unroute('**/api/v1/**');
  await mockBaseApi(page, EMPLOYEE_USER);
  await page.goto('/dashboard');
  await expect(page.locator('#hauptinhalt')).toBeVisible();
  expect(page.url()).toContain('/dashboard');
});

test('#301 Demo-Tour wartet auf Branchen-Dialog (Später & Escape)', async ({ page }, testInfo) => {
  const errors = trackErrors(page);
  await seedSession(page, ADMIN_USER);
  await mockBaseApi(page, ADMIN_USER, { demoMode: true, auswahlOffen: true, delayMs: 250 });

  await page.goto('/cockpit');

  // Während verzögertem Laden darf die Tour NICHT vorab erscheinen.
  await page.waitForTimeout(180);
  await expect(page.getByTestId('demo-tour-overlay')).toHaveCount(0);

  // Sobald der Branchen-Dialog offen ist, bleibt die Tour geschlossen.
  await expect(page.getByTestId('preset-onboarding-overlay')).toBeVisible();
  await page.waitForTimeout(600);
  await expect(page.getByTestId('demo-tour-overlay')).toHaveCount(0);
  await assertNoHorizontalOverflow(page);
  await page.screenshot({ path: shotPath(testInfo, '301-1-branch-dialog-only'), fullPage: false });

  // Nach "Später" startet die geführte Tour sauber allein.
  await page.getByRole('button', { name: 'Später' }).click();
  await expect(page.getByTestId('preset-onboarding-overlay')).toHaveCount(0);
  await expect(page.getByTestId('demo-tour-overlay')).toBeVisible();
  await assertNoHorizontalOverflow(page);
  await page.screenshot({ path: shotPath(testInfo, '301-2-tour-after-branch'), fullPage: false });

  // Gegenprobe: Escape schließt den Branchen-Dialog, ohne die Tour als gesehen zu schlucken.
  await page.evaluate(() => {
    sessionStorage.clear();
    localStorage.removeItem('timestamps_demo_tour_seen_app_v1');
  });
  await page.goto('/cockpit');
  await expect(page.getByTestId('preset-onboarding-overlay')).toBeVisible();
  await expect(page.getByTestId('demo-tour-overlay')).toHaveCount(0);
  await page.keyboard.press('Escape');
  await expect(page.getByTestId('preset-onboarding-overlay')).toHaveCount(0);
  await expect(page.getByTestId('demo-tour-overlay')).toBeVisible();

  expect(errors).toEqual([]);
});
