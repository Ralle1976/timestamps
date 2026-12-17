/**
 * Visual-Proof MS 11: 6-Gruppen-Sidebar, Live-KPI-Cockpit, strikte
 * Admin-Trennung und IST-Kalender (Team-Ansicht + Tag-Granularitaet).
 *
 * Die App laeuft als Vite-Dev-Server, alle API-Antworten kommen aus
 * ms11-fixtures.ts. Geprueft wird Desktop (1440x900) und Mobil (Pixel 7).
 */
import { test, expect, type Page } from '@playwright/test';
import path from 'node:path';
import { ADMIN_USER, api, GRUPPEN_LABELS } from './ms11-fixtures';

const AUSGABE = path.join(process.cwd(), 'visual-proof');

test.beforeEach(async ({ page }) => {
  await page.addInitScript((user) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem('auth-storage', JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 }));
  }, ADMIN_USER);
});

/**
 * Kein waagerechtes Scrollen — der echte User-Befund.
 *
 * scrollWidth des Dokuments zaehlt auch abgeschnittenen Inhalt mit (z. B.
 * die sr-only-Spalten in der scrollbaren Team-Matrix). Entscheidend ist, ob
 * das Fenster wirklich scrollt.
 */
async function keinHorizontalerUeberlauf(page: Page): Promise<void> {
  const ergebnis = await page.evaluate(() => {
    window.scrollTo(9999, 0);
    const seite = window.scrollX;
    window.scrollTo(0, 0);
    const nav = document.querySelector(
      'nav[aria-label="Mobile Navigation"], aside[aria-label="Desktop Hauptnavigation"]',
    );
    let navigation = 0;
    if (nav) {
      nav.scrollLeft = 9999;
      navigation = nav.scrollLeft;
      nav.scrollLeft = 0;
    }
    return { seite, navigation };
  });
  expect(ergebnis.seite, 'Seite scrollt waagerecht').toBe(0);
  expect(ergebnis.navigation, 'Navigation scrollt waagerecht').toBe(0);
}

// ===== A: Live-KPI-Cockpit ==============================================

test('Cockpit mit Live-Kennzahlen', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page);
  await page.goto('/cockpit');
  await expect(page.getByText('9', { exact: true }).first()).toBeVisible();
  await expect(page.getByText(/Stand:/)).toBeVisible();
  await keinHorizontalerUeberlauf(page);
  await page.screenshot({ path: path.join(AUSGABE, 'ms11-cockpit-kpi.png'), fullPage: true });
});

test('Cockpit mobil', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobil', 'Mobile Ansicht');
  await api(page);
  await page.goto('/cockpit');
  await expect(page.getByText(/Stand:/)).toBeVisible();
  await keinHorizontalerUeberlauf(page);
  await page.screenshot({ path: path.join(AUSGABE, 'ms11-cockpit-kpi-mobil.png'), fullPage: true });
});

// ===== B: 6-Gruppen-Sidebar ohne 1440px-Ueberlauf =======================

test('Sidebar zeigt 6 Gruppen ohne Ueberlauf bei 1440px', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page);
  await page.goto('/cockpit');

  const sidebar = page.getByTestId('desktop-sidebar-nav');
  await expect(sidebar).toBeVisible();
  const gruppen = sidebar.locator('[data-nav-group]');
  await expect(gruppen).toHaveCount(6);
  const ueberschriften = (await sidebar.locator('[data-nav-group] > button > span').allInnerTexts()).map((t) =>
    t.trim().toLowerCase(),
  );
  const erlaubt = GRUPPEN_LABELS.map((label) => label.toLowerCase());
  expect(ueberschriften).toEqual(erlaubt);
  await keinHorizontalerUeberlauf(page);
  await page.screenshot({ path: path.join(AUSGABE, 'ms11-sidebar-6-gruppen.png'), fullPage: false });
});

test('Mobile Bottom-Nav zeigt maximal 5 Tabs ohne Drawer', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobil', 'Mobile Ansicht');
  await api(page);
  await page.goto('/cockpit');
  const bottomNav = page.getByTestId('mobile-bottom-nav');
  await expect(bottomNav).toBeVisible();
  await expect(page.getByTestId('mobile-backoffice-banner')).toBeVisible();
  const tabCount = await bottomNav.locator('a').count();
  expect(tabCount).toBeGreaterThanOrEqual(3);
  expect(tabCount).toBeLessThanOrEqual(5);
  await keinHorizontalerUeberlauf(page);
  await page.screenshot({ path: path.join(AUSGABE, 'ms11-sidebar-drawer-mobil.png'), fullPage: true });
});

// ===== C: Strikte Admin-Trennung =======================================

test('Admin sieht keinen Stempelbereich', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page);
  await page.goto('/cockpit');

  const navigation = page.getByTestId('desktop-sidebar-nav');
  await expect(navigation).toBeVisible();
  await expect(navigation.getByText('Meine Zeit', { exact: true })).toHaveCount(0);
  await expect(navigation.getByText('Zeiterfassung', { exact: true })).toHaveCount(0);
  await page.screenshot({ path: path.join(AUSGABE, 'ms11-admin-ohne-stempel.png'), fullPage: false });
});

test('Stempelroute ist fuer Admin gesperrt', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page);
  await page.goto('/dashboard');
  await expect(page.getByText('Zugriff verweigert')).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms11-stempelroute-gesperrt.png'), fullPage: false });
});

// ===== D: IST-Kalender ==================================================

test('Kalender startet fuer Admin in der Team-Ansicht', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page);
  await page.goto('/kalender');
  const table = page.getByRole('table');
  await expect(table.getByText('Lukas Becker').first()).toBeVisible();
  await expect(table.getByText('Jan Hoffmann').first()).toBeVisible();
  await keinHorizontalerUeberlauf(page);
  await page.screenshot({ path: path.join(AUSGABE, 'ms11-kalender-team.png'), fullPage: true });
});

test('Kalender mit Tag-Ansicht', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page);
  await page.goto('/kalender');
  await page.getByRole('button', { name: 'Tag', exact: true }).click();
  await expect(page.getByText('Tag', { exact: true })).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms11-kalender-tag.png'), fullPage: true });
});

test('Kalender mobil in Team-Ansicht', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobil', 'Mobile Ansicht');
  await api(page);
  await page.goto('/kalender');
  await expect(page.getByRole('table').getByText('Lukas Becker').first()).toBeVisible();
  await keinHorizontalerUeberlauf(page);
  await page.screenshot({ path: path.join(AUSGABE, 'ms11-kalender-team-mobil.png'), fullPage: true });
});
