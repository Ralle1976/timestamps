/**
 * Visual-Proof MS10 (Leitstand): Planungstafel mit Filtern/Farbthemen/
 * Zoom, A4/A3-Druckseite und abkoppelbarer DSGVO-Zweitmonitor.
 *
 * Die App laeuft als Vite-Dev-Server; alle API-Antworten kommen aus
 * e2e-visual/ms10-fixtures.ts. Die Screenshots zeigen die echten
 * Komponenten mit realistischen Zustaenden — kein Mockup.
 */
import { test, expect, type Page } from '@playwright/test';
import path from 'node:path';
import { ADMIN_USER, ANSICHTEN, BOARD, MONITOR_BOARD } from './ms10-fixtures';

const AUSGABE = path.join(process.cwd(), 'visual-proof');
const MONITOR_TOKEN = 'a'.repeat(64);

const CORS = {
  'access-control-allow-origin': '*',
  'access-control-allow-headers': '*',
  'access-control-allow-methods': 'GET,POST,PUT,DELETE,OPTIONS',
};

async function apiBeantworten(page: Page): Promise<void> {
  await page.route('**/api/v1/**', async (route) => {
    const anfrage = route.request();
    const pfad = new URL(anfrage.url()).pathname.replace('/api/v1', '');
    const methode = anfrage.method();

    const json = (daten: unknown, status = 200) =>
      route.fulfill({
        status,
        headers: { ...CORS, 'content-type': 'application/json' },
        body: JSON.stringify(daten),
      });

    if (methode === 'OPTIONS') return route.fulfill({ status: 204, headers: CORS });
    if (methode !== 'GET') {
      if (pfad === '/planungstafel/monitor/pin/verify') return json({ status: 'ok' });
      return json({});
    }

    if (pfad === '/auth/me') return json(ADMIN_USER);
    if (pfad === '/planungstafel/board') return json(BOARD);
    if (pfad === '/planungstafel/ansichten') return json(ANSICHTEN);
    if (pfad === '/planungstafel/monitor/board') return json(MONITOR_BOARD);

    return json({});
  });
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript((user) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 }),
    );
  }, ADMIN_USER);
  await apiBeantworten(page);
});

test('Leitstand Wochenansicht mit Filtern, Farben und Konflikt', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await page.goto('/planer');
  await expect(page.getByRole('heading', { name: /SOLL-Ressourcenplaner/ })).toBeVisible();
  await page.getByLabel('Startdatum').fill('2026-12-07');
  const tabelle = page.getByRole('table');
  await expect(tabelle.getByText('Anna Schmitt').first()).toBeVisible();
  await expect(tabelle.getByText('Kolonne A').first()).toBeVisible();
  await expect(tabelle.getByText('Krankheit').first()).toBeVisible();
  await expect(page.getByRole('checkbox', { name: 'Nur Konflikte' })).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms10-planer-woche.png'), fullPage: true });
});

test('Zoomstufe Stunde: 24 Stundenspalten', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await page.goto('/planer');
  await page.getByLabel('Startdatum').fill('2026-12-07');
  await page.getByLabel('Zoomstufe').selectOption('stunde');
  await expect(page.getByRole('columnheader', { name: '08', exact: true })).toBeVisible();
  await expect(page.getByRole('columnheader', { name: '23', exact: true })).toBeVisible();
  const spalten = await page.getByRole('columnheader').count();
  expect(spalten).toBe(25); // Mitarbeiter + 24 Stunden
  await page.screenshot({ path: path.join(AUSGABE, 'ms10-planer-stunde.png'), fullPage: true });
});

test('Hochkontrast-Thema mit Qualifikations-Farbmodus', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await page.goto('/planer');
  await page.getByLabel('Startdatum').fill('2026-12-07');
  await page.getByLabel('Farbthema').selectOption('kontrast');
  await page.getByLabel('Farbmodus').selectOption('qualifikation');
  await page.getByLabel('Zeilenhöhe').selectOption('kompakt');
  await expect(page.getByRole('table').getByText('Kranführer').first()).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms10-planer-kontrast.png'), fullPage: true });
});

test('Druck A4/A3 Querformat: vier Dokumente ohne Lohn-/Kostensaetze', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await page.goto('/planer/druck?von=2026-12-07&bis=2026-12-13');
  await expect(page.getByRole('heading', { name: /Wochen-Einsatzplan/ })).toBeVisible();
  await expect(page.getByText('Baustellen-Besetzung').first()).toBeVisible();
  await expect(page.getByText('Maschinen-Belegung').first()).toBeVisible();
  await expect(page.getByText('4-Schicht-Plan').first()).toBeVisible();
  await expect(page.getByText(/Ohne Lohn-\/Kostensätze/).first()).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms10-druck-a4.png'), fullPage: true });
  await page.getByRole('button', { name: 'A3 Querformat' }).click();
  await page.screenshot({ path: path.join(AUSGABE, 'ms10-druck-a3.png'), fullPage: true });
});

test('Zweitmonitor: PIN-Sperre vor Daten, DSGVO-Maske im Live-Bild', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await page.addInitScript((token) => {
    localStorage.setItem('timestamps.monitor.token', token);
  }, MONITOR_TOKEN);
  await page.goto('/planer/monitor');
  await expect(page.getByRole('heading', { name: 'Monitor-PIN' })).toBeVisible();
  // Vor der PIN darf kein Board-Inhalt im DOM stehen
  expect(await page.locator('body').innerText()).not.toContain('Anna Schmitt');
  await page.screenshot({ path: path.join(AUSGABE, 'ms10-monitor-pin.png') });

  await page.locator('input[inputmode="numeric"]').fill('1234');
  await page.getByRole('button', { name: 'Entsperren' }).click();
  await expect(page.getByText(/Team-Übersicht \(DSGVO-maskiert\)/)).toBeVisible();
  await expect(page.getByText('Anna Schmitt')).toBeVisible();
  await expect(page.getByText('Abwesend').first()).toBeVisible();

  const inhalt = await page.locator('body').innerText();
  expect(inhalt).not.toMatch(/Krankheit|Urlaub|Diagnose|Stundensatz|€/);
  await page.screenshot({ path: path.join(AUSGABE, 'ms10-monitor-live.png'), fullPage: true });
});

test('Planungstafel mobil ohne seitlichen Seiten-Scroll', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobil', 'Mobile Ansicht');
  await page.goto('/planer');
  await expect(page.getByText('Anna Schmitt').first()).toBeVisible();
  const seitenScroll = await page.evaluate(() => {
    window.scrollTo(9999, 0);
    return window.scrollX;
  });
  expect(seitenScroll).toBe(0);
  await page.screenshot({ path: path.join(AUSGABE, 'ms10-planer-mobil.png'), fullPage: true });
});
