/**
 * Regression & Visual-Proof Spec fuer QA Issues #40, #41, #45, #46, #47:
 * - #40: Header "Abmelden" bleibt bei laufender Schicht von 640px-1280px komplett sichtbar
 * - #41: /stundenzettel fuer reine Mitarbeiter im Stundenzettel-Preset erreichbar (Desktop, Tablet, Mobile)
 * - #45: Serveruhr-Popover < 1024px folgt Resize/Scroll (schliesst bei off-screen Trigger) und scrollt auf kurzen Viewports
 * - #46: Header bei 200% Textgroesse (32px root) auf 360px & 390px schneidet weder Serveruhr noch "Abmelden" ab
 * - #47: Zeitquelle NTP-Fallback zeigt Warnzustand statt gruenem ShieldCheck
 */
import path from 'node:path';
import { expect, test, type Page } from '@playwright/test';

const SHOT_DIR = process.env.QA_SHOT_DIR || '';

async function maybeShot(page: Page, name: string): Promise<void> {
  if (!SHOT_DIR) return;
  await page.screenshot({ path: path.join(SHOT_DIR, name), fullPage: false });
}

const EMPLOYEE = {
  id: '33333333-3333-3333-3333-333333333333',
  email: 'mitarbeiter@example.com',
  vorname: 'Max',
  nachname: 'Mustermann',
  rolle: 'mitarbeiter',
  erfassungsmodus: 'kommen_gehen',
  erfasst_eigene_zeit: true,
  darf_stempeln: true,
  tenant_id: '22222222-2222-2222-2222-222222222222',
};

interface MockOptions {
  stempeluhrEnabled?: boolean;
  stundenzettelEnabled?: boolean;
  checkedIn?: boolean;
  ntpFallback?: boolean;
  clientDriftMs?: number;
}

async function setupMockSession(page: Page, opts: MockOptions = {}): Promise<void> {
  const {
    stempeluhrEnabled = true,
    stundenzettelEnabled = true,
    checkedIn = true,
    ntpFallback = false,
    clientDriftMs = 0,
  } = opts;

  await page.addInitScript((user) => {
    localStorage.setItem('timestamps_access_token', 'visual-token');
    localStorage.setItem('timestamps_refresh_token', 'visual-refresh');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 })
    );
  }, EMPLOYEE);

  // Catch-all FIRST (Playwright evaluates page.route handlers in LIFO order)
  await page.route('**/api/v1/**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );

  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(EMPLOYEE) })
  );

  await page.route('**/api/v1/branchen/einstellungen', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        preset: stempeluhrEnabled ? 'voll' : 'stundenzettel',
        flags: {
          stempeluhr: stempeluhrEnabled,
          stundenzettel: stundenzettelEnabled,
          kolonnen: false,
          schichtplan: true,
          auftragsbuchung: true,
          kiosk: false,
          zertifikate: false,
        },
      }),
    })
  );

  await page.route('**/api/v1/zeiterfassung/server-zeit', (route) => {
    const serverDate = new Date(Date.now() + clientDriftMs);
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        server_utc: serverDate.toISOString(),
        zeitzone: 'Europe/Berlin',
        lokale_zeit: serverDate.toISOString(),
        wochentag: 'Donnerstag',
        sommerzeit: false,
        zeitzonen_kuerzel: 'MEZ',
        jahreszeit_label: 'Winterzeit (MEZ, UTC+1)',
        utc_offset_minuten: 60,
        zeitquelle_modus: 'ntp_abgleich',
        zeitserver: 'ptbtime1.ptb.de',
        abgleich_ok: !ntpFallback,
        abgleich_quelle: ntpFallback ? null : 'ptbtime1.ptb.de',
        abgleich_drift_ms: ntpFallback ? null : 12,
        abgleich_fehler: ntpFallback ? 'Zeitserver timeout' : null,
      }),
    });
  });

  await page.route('**/api/v1/zeiterfassung/history*', (route) => {
    const entries = checkedIn
      ? [
          {
            id: 'e1',
            user_id: EMPLOYEE.id,
            typ: 'kommen',
            timestamp: new Date(Date.now() - 3600_000).toISOString(),
            created_at: new Date(Date.now() - 3600_000).toISOString(),
          },
        ]
      : [];
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(entries),
    });
  });

  await page.route('**/api/v1/zeiterfassung/meine/status', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        erfasst_eigene_zeit: true,
        darf_stempeln: true,
        ist_readonly: false,
        status: checkedIn ? 'arbeitet' : 'ruht',
        letzter_eintrag_typ: checkedIn ? 'kommen' : null,
        letzter_eintrag_am: checkedIn ? new Date(Date.now() - 3600_000).toISOString() : null,
        heute_eintraege: checkedIn ? 1 : 0,
        ruhezeit_aktiv: false,
      }),
    })
  );

  await page.route('**/api/v1/hinweise/zaehler', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ hinweis: 0, warnung: 0, kritisch: 0 }) })
  );

  await page.route('**/api/v1/branding/public', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ brand_name: 'TimeStamps', theme_preset: 'bau_orange' }) })
  );
}

async function assertElementInsideViewport(page: Page, selector: string, label: string): Promise<void> {
  const loc = page.locator(selector).first();
  await expect(loc, `${label} muss sichtbar sein`).toBeVisible();
  const box = await loc.boundingBox();
  const vp = page.viewportSize()!;
  expect(box, `${label} braucht BoundingBox`).not.toBeNull();
  expect(box!.x, `${label} x >= 0`).toBeGreaterThanOrEqual(0);
  expect(box!.x + box!.width, `${label} rechts <= ${vp.width}`).toBeLessThanOrEqual(vp.width + 0.5);
}

test('Header #40: Abmelden und Serveruhr bleiben eingestempelt von 640px bis 1280px komplett im Viewport', async ({ page }) => {
  await setupMockSession(page, { checkedIn: true });
  await page.setViewportSize({ width: 640, height: 360 });
  await page.goto('/dashboard');
  await expect(page.getByTestId('header-stamp-pause')).toBeVisible();

  for (const [width, height] of [
    [640, 360],
    [768, 1024],
    [844, 390],
    [1024, 768],
    [1280, 800],
  ]) {
    await page.setViewportSize({ width, height });
    await page.waitForTimeout(80);
    await assertElementInsideViewport(page, 'button[aria-label="Abmelden"]', `Abmelden@${width}`);
    await assertElementInsideViewport(page, '[data-testid="server-live-clock-trigger"]', `Clock@${width}`);
    if (width === 768) {
      await maybeShot(page, 'header-40-tablet-768-checked-in.png');
    }
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow, `Kein horizontaler Overflow bei ${width}px`).toBeLessThanOrEqual(0);
  }
});

test('Header #46: 200%-Textgroesse (32px) schneidet auf 360px und 390px weder Uhr noch Abmelden ab', async ({ page }) => {
  await setupMockSession(page, { checkedIn: true });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/dashboard');
  await page.addStyleTag({ content: 'html { font-size: 32px !important; }' });
  await page.waitForTimeout(100);

  for (const [width, height] of [
    [390, 844],
    [360, 640],
  ]) {
    await page.setViewportSize({ width, height });
    await page.waitForTimeout(100);
    await assertElementInsideViewport(page, 'button[aria-label="Abmelden"]', `Abmelden@200%-${width}`);
    await assertElementInsideViewport(page, '[data-testid="server-live-clock-trigger"]', `Clock@200%-${width}`);
    await assertElementInsideViewport(page, '[data-testid="header-stamp-primary"]', `Stamp@200%-${width}`);
    if (width === 390) {
      await maybeShot(page, 'header-46-iphone13-font200.png');
    }
  }
});

test('Serveruhr #45 & #47: Scroll/Resize-Stabilitaet, Kurz-Viewport-Scroll & NTP-Fallback-Warnung', async ({ page }) => {
  await setupMockSession(page, {
    checkedIn: false,
    ntpFallback: true,
    clientDriftMs: 47 * 60_000,
  });
  await page.setViewportSize({ width: 390, height: 664 });
  await page.goto('/dashboard');

  const trigger = page.getByTestId('server-live-clock-trigger');
  await trigger.click();
  const popover = page.getByTestId('server-live-clock-popover');
  await expect(popover).toBeVisible();

  // #47: NTP-Fallback zeigt Warning statt gruenem ShieldCheck
  const badge = page.getByTestId('server-clock-source-badge');
  await expect(badge).toHaveAttribute('data-source-state', 'fallback');
  await expect(badge).toContainText('Zeitserver nicht erreichbar');
  await maybeShot(page, 'clock-47-ntp-fallback-popover-390.png');

  // #45 Fall 2: Resize 390 -> 800 haelt Abstand ~8px zum Trigger
  await page.setViewportSize({ width: 800, height: 600 });
  await page.waitForTimeout(100);
  const triggerBox = await trigger.boundingBox();
  const popBox = await popover.boundingBox();
  expect(triggerBox && popBox).toBeTruthy();
  const gapPx = Math.round(popBox!.y - (triggerBox!.y + triggerBox!.height));
  expect(gapPx).toBeGreaterThanOrEqual(4);
  expect(gapPx).toBeLessThanOrEqual(14);

  // #45 Fall 3: Kurzer Viewport 568x320 mit Drift-Hinweis clippt nicht am unteren Rand
  await page.setViewportSize({ width: 568, height: 320 });
  await page.waitForTimeout(100);
  const shortPopBox = await popover.boundingBox();
  expect(shortPopBox!.y + shortPopBox!.height).toBeLessThanOrEqual(320);

  // #45 Fall 1: Seite weit scrollen bis Trigger ausserhalb liegt -> Popover schliesst sauber
  await page.setViewportSize({ width: 390, height: 664 });
  await page.waitForTimeout(80);
  await page.evaluate(() => {
    const spacer = document.createElement('div');
    spacer.style.height = '2000px';
    document.body.appendChild(spacer);
    window.scrollTo(0, 500);
  });
  await page.waitForTimeout(120);
  await expect(popover).toBeHidden();
});

test('Navigation #41: /stundenzettel ist im Stundenzettel-Preset fuer Mitarbeiter auf allen Viewports erreichbar', async ({ page }) => {
  await setupMockSession(page, { stempeluhrEnabled: false, stundenzettelEnabled: true, checkedIn: false });
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto('/stundenzettel');

  await expect(page.locator('[data-testid="desktop-sidebar-nav"] a[href="/stundenzettel"]')).toBeVisible();
  await maybeShot(page, 'nav-41-stundenzettel-desktop-1280.png');

  await page.setViewportSize({ width: 768, height: 1024 });
  await page.waitForTimeout(80);
  await expect(page.locator('[data-testid="tablet-nav-rail"] a[href="/stundenzettel"]')).toBeVisible();

  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(80);
  await expect(page.locator('[data-testid="mobile-bottom-nav"] a[href="/stundenzettel"]')).toBeVisible();
});
