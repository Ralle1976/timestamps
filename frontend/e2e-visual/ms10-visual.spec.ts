/**
 * Visual-Proof MS10 (Leitstand): Planer 2.0 mit Zeithorizonten, Filtern und
 * Farbmodus, A4/A3-Druckseite und abkoppelbarem DSGVO-Zweitmonitor.
 *
 * Die App laeuft als Vite-Dev-Server; alle API-Antworten kommen aus dem
 * zustandsbehafteten Mock (e2e-visual/ms14-api-fixtures.ts). Die
 * Screenshots zeigen die echten Komponenten mit realistischen Zustaenden.
 */
import { test, expect } from '@playwright/test';
import path from 'node:path';
import { mockApi, setupAuth } from './ms14-api-fixtures';
import { ANNA, ANSICHTEN, MONITOR_BOARD } from './ms10-fixtures';

const AUSGABE = path.join(process.cwd(), 'visual-proof');
const MONITOR_TOKEN = 'a'.repeat(64);

test.beforeEach(async ({ page }) => {
  await setupAuth(page);
  await mockApi(page, { ansichten: ANSICHTEN, monitorBoard: MONITOR_BOARD });
});

test('Leitstand Wochenansicht mit Auftrags-Dock, Auslastung und Konflikt', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await page.goto('/planer');
  await expect(page.getByRole('heading', { name: /Ressourcenplaner/ })).toBeVisible();
  const tabelle = page.getByRole('table');
  await expect(tabelle.getByText('Anna Schmitt').first()).toBeVisible();
  await expect(tabelle.getByText('Kolonne A').first()).toBeVisible();
  await expect(tabelle.getByText('Krank (LFZ)').first()).toBeVisible();
  await expect(page.getByTestId('planer-dock').getByText('Hamburg')).toBeVisible();
  await page.getByTestId('planer-filter').click();
  await expect(page.getByRole('checkbox', { name: 'Nur Ressourcen mit Konflikten' })).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms10-planer-woche.png'), fullPage: true });
});

test('Zeithorizont zwei Wochen: Kalenderwochen-Spalten mit Wochensummen', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await page.goto('/planer');
  await page.getByTestId('planer-horizont-zweiwochen').click();
    await expect(page.getByTitle('Kalenderwoche 50')).toBeVisible();
    await expect(page.getByTitle('Kalenderwoche 51')).toBeVisible();
  await expect(page.getByRole('img', { name: /^Team · KW 51: / })).toBeVisible();
  await expect(page.getByRole('img', { name: /^Team · 2026-12-14: / })).toBeVisible();
  await expect(page.locator(`[data-testid^="planer-zelle-${ANNA}-"]`)).toHaveCount(14);
  await page.screenshot({ path: path.join(AUSGABE, 'ms10-planer-zweiwochen.png'), fullPage: true });
});

test('Farbmodus Qualifikation und Konfliktfilter', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await page.goto('/planer');
  await page.getByTestId('planer-filter').click();
  await page.getByLabel('Farbmodus').selectOption('qualifikation');
  // Die Tafel trägt die Farbe, die Legende nennt die Qualifikation dazu.
  await expect(page.getByLabel('Legende').getByText('Kranführer').first()).toBeVisible();

  await page.getByRole('checkbox', { name: 'Nur Ressourcen mit Konflikten' }).check();
  await expect(page.getByRole('table').getByText('Frida Wolf')).toHaveCount(0);
  await expect(page.getByRole('table').getByText('Anna Schmitt').first()).toBeVisible();
  await expect(page.getByTestId('planer-aktionsleiste').getByRole('status')).toContainText('Konflikte im Zeitraum');
  await page.screenshot({ path: path.join(AUSGABE, 'ms10-planer-konfliktfilter.png'), fullPage: true });
});

test('Druck A4/A3 Querformat: vier Dokumente ohne Lohn-/Kostensaetze', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await page.goto('/planer/druck?von=2026-12-07&bis=2026-12-13');
  await expect(page.getByRole('heading', { name: 'TimeStamps — Wochen-Einsatzplan', exact: true })).toBeVisible();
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
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/planer');
  await page.getByTestId('planer-mobile-ansicht-tafel').click();
  await expect(page.getByRole('table').getByText('Anna Schmitt').first()).toBeVisible();
  const seitenScroll = async () => page.evaluate(() => {
    window.scrollTo(9999, 0);
    return window.scrollX;
  });
  expect(await seitenScroll()).toBe(0);
  await page.screenshot({ path: path.join(AUSGABE, 'ms10-planer-mobil.png'), fullPage: true });

  await page.getByTestId('planer-horizont-monat').click();
  await expect(page.locator(`[data-testid^="planer-zelle-${ANNA}-"]`)).toHaveCount(31);
  expect(await seitenScroll()).toBe(0);
  await page.screenshot({ path: path.join(AUSGABE, 'ms10-planer-mobil-monat.png'), fullPage: true });
});
