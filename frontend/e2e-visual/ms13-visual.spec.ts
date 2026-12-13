/**
 * Visual-Proof MS 13: Branchen-Onboarding, Stundenzettel, Kiosk-Terminal,
 * Pausenautomatik, Hinweise und Zertifikate.
 *
 * Die App laeuft als Vite-Dev-Server, alle API-Antworten kommen aus
 * ms13-fixtures.ts. Die Screenshots zeigen die echten Komponenten mit
 * realistischen Zustaenden - gefuellt, leer und im Fehlerfall.
 */
import { test, expect, type Page } from '@playwright/test';
import path from 'node:path';
import { ADMIN_USER, AUFTRAG, EINSTELLUNGEN_OFFEN, HINWEISE, STAMPEL_USER, TENANT, api } from './ms13-fixtures';

const AUSGABE = path.join(process.cwd(), 'visual-proof');

/** Init-Script in Registrierungs-Reihenfolge: der letzte Login gewinnt. */
function einloggen(page: Page, user: typeof ADMIN_USER): Promise<void> {
  return page.addInitScript((u) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem('auth-storage', JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 }));
  }, user);
}

test.beforeEach(async ({ page }) => {
  await einloggen(page, ADMIN_USER);
});

async function kioskEinrichten(page: Page): Promise<void> {
  await page.addInitScript((tenant) => {
    localStorage.setItem(
      'timestamps-kiosk-terminal',
      JSON.stringify({ tenant_id: tenant, tenant_name: 'Werkstatt' }),
    );
  }, TENANT);
}

// ===== A: Branchen & Stundenzettel ======================================

test('Branchen-Onboarding-Dialog', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page, { einstellungen: EINSTELLUNGEN_OFFEN });
  await page.goto('/hinweise');
  await expect(page.getByRole('dialog')).toBeVisible();
  await expect(page.getByText('Welche Branche passt zu Ihrem Betrieb?')).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-onboarding.png'), fullPage: false });
});

test('Branchen-Onboarding mobil', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobil', 'Mobile Ansicht');
  await api(page, { einstellungen: EINSTELLUNGEN_OFFEN });
  await page.goto('/hinweise');
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-onboarding-mobil.png'), fullPage: true });
});

test('Branchen-Einstellungen mit Ueberschreibung', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page);
  await page.goto('/einstellungen/branchen');
  await expect(page.getByRole('heading', { name: 'Branche & Module' })).toBeVisible();
  await expect(page.getByText('abweichend vom Preset').first()).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-branchen-einstellungen.png'), fullPage: true });
});

test('Stundenzettel-Matrix im Entwurf', async ({ page }, testInfo) => {
  await einloggen(page, STAMPEL_USER);
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page, { user: STAMPEL_USER });
  await page.goto('/stundenzettel');
  await page.getByRole('button', { name: /Woche ab 07\.12\.2026/ }).click();
  await expect(page.getByRole('button', { name: 'Entwurf speichern' })).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-stundenzettel-matrix.png'), fullPage: true });
});

test('Stundenzettel-Matrix mobil', async ({ page }, testInfo) => {
  await einloggen(page, STAMPEL_USER);
  test.skip(testInfo.project.name !== 'mobil', 'Mobile Ansicht');
  await api(page, { user: STAMPEL_USER });
  await page.goto('/stundenzettel');
  await page.getByRole('button', { name: /Woche ab 07\.12\.2026/ }).click();
  await expect(page.getByRole('button', { name: 'Entwurf speichern' })).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-stundenzettel-matrix-mobil.png'), fullPage: true });
});

test('Stundenzettel-Inbox mit offener Abgabe', async ({ page }, testInfo) => {
  await einloggen(page, STAMPEL_USER);
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page, { user: STAMPEL_USER });
  await page.goto('/stundenzettel');
  await expect(page.getByRole('heading', { name: 'Zur Freigabe' })).toBeVisible();
  await expect(page.getByText('Max Beispiel').first()).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-stundenzettel-inbox.png'), fullPage: true });
});

test('Stundenzettel: Abgabe blockiert durch Stempel', async ({ page }, testInfo) => {
  await einloggen(page, STAMPEL_USER);
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page, { user: STAMPEL_USER });
  await page.goto('/stundenzettel');
  await page.getByRole('button', { name: /Woche ab 07\.12\.2026/ }).click();
  await page.getByRole('button', { name: 'Abgeben', exact: true }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Abgeben', exact: true }).click();
  await expect(page.getByText(/Bereits gestempelte Tage/)).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-stundenzettel-stempelkonflikt.png'), fullPage: true });
});

test('Stundenzettel leer', async ({ page }, testInfo) => {
  await einloggen(page, STAMPEL_USER);
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page, { stundenzettel: [], user: STAMPEL_USER });
  await page.goto('/stundenzettel');
  await expect(page.getByText('Noch kein Stundenzettel in diesem Jahr.')).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-stundenzettel-leer.png'), fullPage: true });
});

// ===== B: Kiosk & Pausenautomatik =======================================

test('Kiosk-Identifikation mit Tastenfeld', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page);
  await kioskEinrichten(page);
  await page.goto('/kiosk');
  await expect(page.getByText('Anmeldung am Terminal')).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-kiosk-ident.png'), fullPage: false });
});

test('Kiosk-Identifikation mobil', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobil', 'Mobile Ansicht');
  await api(page);
  await kioskEinrichten(page);
  await page.goto('/kiosk');
  await expect(page.getByText('Anmeldung am Terminal')).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-kiosk-ident-mobil.png'), fullPage: true });
});

async function kioskAnmelden(page: Page): Promise<void> {
  for (const ziffer of ['2', '5', '8', '0']) {
    await page.getByRole('button', { name: ziffer, exact: true }).click();
  }
  await expect(page.getByRole('button', { name: 'Pause beginnen' })).toBeVisible();
}

test('Kiosk-Status nach Anmeldung', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page);
  await kioskEinrichten(page);
  await page.goto('/kiosk');
  await kioskAnmelden(page);
  await expect(page.getByText(/Schicht seit/)).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-kiosk-status.png'), fullPage: false });
});

test('Kiosk mit Auftragsauswahl', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page);
  await kioskEinrichten(page);
  await page.goto('/kiosk');
  await kioskAnmelden(page);
  await page.getByLabel('Auftrag für den nächsten Stempel').selectOption(AUFTRAG);
  await expect(page.getByLabel('Auftrag für den nächsten Stempel')).toHaveValue(AUFTRAG);
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-kiosk-auftrag.png'), fullPage: false });
});

test('Kiosk-Sperre nach Fehlversuchen', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page, { kioskSessionStatus: 429 });
  await kioskEinrichten(page);
  await page.goto('/kiosk');
  for (const ziffer of ['2', '5', '8', '0']) {
    await page.getByRole('button', { name: ziffer, exact: true }).click();
  }
  await expect(page.getByRole('alert')).toContainText(/Fehlversuche|zu viele Anfragen/i);
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-kiosk-sperre.png'), fullPage: false });
});

test('Kiosk-Verwaltung mit Zugaengen', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page);
  await page.goto('/kiosk/verwaltung');
  await expect(page.getByRole('heading', { name: 'Kiosk-Zugänge' })).toBeVisible();
  await expect(page.getByText('Max Beispiel')).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-kiosk-verwaltung.png'), fullPage: true });
});

test('Kiosk-Badge mit QR-Code', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page);
  await page.route('**/api/v1/kiosk/verwaltung/*/badge', (route) =>
    route.fulfill({
      status: 201,
      contentType: 'application/json',
      body: JSON.stringify({
        badge_token: 'ZR1demoTokenNurEinmalSichtbar123456',
        qr_inhalt: 'ZR1:ZR1demoTokenNurEinmalSichtbar123456',
      }),
    }),
  );
  await page.goto('/kiosk/verwaltung');
  await page.getByRole('button', { name: 'Badge', exact: true }).first().click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await expect(page.locator('img[alt^="QR-Code"]')).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-kiosk-badge.png'), fullPage: false });
});

test('Pausenautomatik mit Vorschau', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page);
  await page.goto('/pausen-automatik');
  await page.getByRole('button', { name: 'Vorschau', exact: true }).click();
  await expect(page.getByText(/1 Pausen würden ergänzt/)).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-pausenautomatik.png'), fullPage: true });
});

// ===== C: Hinweise & Zertifikate ========================================

test('Hinweise gefuellt', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page);
  await page.goto('/hinweise');
  await expect(page.getByText('Vergessene Ausstempelung')).toBeVisible();
  await expect(page.getByText('Zertifikat abgelaufen')).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-hinweise.png'), fullPage: true });
});

test('Hinweise mobil', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobil', 'Mobile Ansicht');
  await api(page);
  await page.goto('/hinweise');
  await expect(page.getByText('Vergessene Ausstempelung')).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-hinweise-mobil.png'), fullPage: true });
});

test('Hinweise leer', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page, { hinweise: { ...HINWEISE, hinweise: [], zaehler: { warnung: 0, kritisch: 0 } } });
  await page.goto('/hinweise');
  await expect(page.getByText('Keine offenen Hinweise.')).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-hinweise-leer.png'), fullPage: true });
});

test('Hinweis-Regeln bearbeiten', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page);
  await page.goto('/hinweise');
  await page.getByRole('button', { name: 'Regeln', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Schwellen' })).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-hinweise-einstellungen.png'), fullPage: true });
});

test('Zertifikate gefuellt', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page);
  await page.goto('/zertifikate');
  await expect(page.getByText('Kranprüfung')).toBeVisible();
  await expect(page.getByText('abgelaufen').first()).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-zertifikate.png'), fullPage: true });
});

test('Zertifikate mobil', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobil', 'Mobile Ansicht');
  await api(page);
  await page.goto('/zertifikate');
  await expect(page.getByText('Kranprüfung')).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-zertifikate-mobil.png'), fullPage: true });
});

test('Zertifikate leer', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop-Ansicht');
  await api(page, { zertifikate: [] });
  await page.goto('/zertifikate');
  await expect(page.getByText('Keine Zertifikate in dieser Ansicht.')).toBeVisible();
  await page.screenshot({ path: path.join(AUSGABE, 'ms13-zertifikate-leer.png'), fullPage: true });
});
