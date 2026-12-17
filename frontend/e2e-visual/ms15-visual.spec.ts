/**
 * Visual-Proof MS 15: Arbeitsunfall-Dokumentation (SGB VII §193) —
 * Liste, Detail mit Frist-Ampel und Aktionen, Erfassungs-Formular.
 * Desktop (1440x900) und Mobil (Pixel 7), API via ms15-fixtures.ts.
 */
import { test, expect, type Page } from '@playwright/test';
import path from 'node:path';
import { ADMIN_USER, api } from './ms15-fixtures';

const AUSGABE = path.join(process.cwd(), 'visual-proof');

test.beforeEach(async ({ page }) => {
  await page.clock.install({ time: new Date('2026-12-09T09:30:00Z') });
  await page.addInitScript((user) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 })
    );
  }, ADMIN_USER);
});

async function apiMock(page: Page): Promise<void> {
  await api(page);
}

test('Unfall-Liste mit Status-Chips und Meldepflicht', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await apiMock(page);
  await page.goto('/arbeitsunfaelle');
  await expect(page.getByText('AU-2026-001')).toBeVisible();
  await expect(page.getByText('AU-2026-004')).toBeVisible();
  // Chips ueber die Zeilen pruefen - getByText greift global auch das
  // (verdeckte) <option> des Filter-Selects heraus.
  await expect(page.getByRole('row', { name: /AU-2026-001/ })).toContainText('Erfasst');
  await expect(page.getByRole('row', { name: /AU-2026-003/ })).toContainText('BG-gemeldet');
  await expect(page.getByRole('row', { name: /AU-2026-004/ })).toContainText('Storniert');
  await page.screenshot({ path: path.join(AUSGABE, 'ms15-unfall-liste.png'), fullPage: true });
});

test('Unfall-Detail mit Frist-Ampel und Aktionen', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await apiMock(page);
  await page.goto('/arbeitsunfaelle');
  await page.getByTestId('unfall-row').first().click();
  await expect(page.getByText('Meldefrist bis 11.12.2026')).toBeVisible();
  await expect(page.getByRole('button', { name: 'BG-Meldung' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Abschluss' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Storno' })).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms15-unfall-detail.png'), fullPage: true });
});

test('Neue Unfall-Dokumentation anlegen', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await apiMock(page);
  await page.goto('/arbeitsunfaelle');
  await page.getByRole('button', { name: 'Neu' }).click();
  await expect(page.getByText('Neue Unfall-Dokumentation')).toBeVisible();
  await expect(page.getByText('Zeugen')).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms15-unfall-form.png'), fullPage: true });
});

test('Unfall-Liste mobil', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobil', 'Mobile-Ansicht');
  await apiMock(page);
  await page.goto('/arbeitsunfaelle');
  await expect(page.getByText('AU-2026-001')).toBeVisible();
  await expect(page.getByRole('row', { name: /AU-2026-003/ })).toContainText('BG-gemeldet');
  await page.screenshot({ path: path.join(AUSGABE, 'ms15-unfall-liste-mobil.png'), fullPage: true });
});
