/**
 * MS14 Planer Tests - Resource Type Selection in /planer
 */
import { test, expect, type Page, type TestInfo } from '@playwright/test';
import path from 'node:path';
import { setupAuth, mockApi } from './ms14-api-fixtures';
import { ANNA, AUFTRAG_NORD, AUFTRAG_SUED, FAHRZEUG_SPRINTER, MASCHINE_BAGGER } from './ms10-fixtures';

const AUSGABE = path.join(process.cwd(), 'visual-proof');
/** Freie Tage der Fixture-Woche: Sprinter am Donnerstag, Bagger am Mittwoch (donnerstags steht er in der Halle). */
const SPRINTER_FREI = '2026-12-10';
const BAGGER_FREI = '2026-12-09';

async function oeffnePlanerTafel(page: Page, testInfo: TestInfo): Promise<void> {
  await page.goto('/planer');
  await expect(page.getByRole('heading', { name: /Ressourcenplaner/ })).toBeVisible({ timeout: 10_000 });
  if (testInfo.project.name === 'mobil') {
    await page.getByTestId('planer-mobile-ansicht-tafel').click();
  }
}

test.describe('Resource Type Selection - Planer (/planer)', () => {
  test.beforeEach(async ({ page }) => {
    await setupAuth(page);
    await mockApi(page);
  });

  test('Step 1: Open Planer and verify Resource Type Switcher', async ({ page }) => {
    await page.goto('/planer');
    await expect(page.getByRole('heading', { name: /Ressourcenplaner/ })).toBeVisible({ timeout: 10_000 });

    const typeSwitcher = page.getByTestId('planer-ressourcentyp');
    await expect(typeSwitcher).toBeVisible();
    await expect(page.getByTestId('planer-ressourcentyp-alle')).toBeVisible();
    await expect(page.getByTestId('planer-ressourcentyp-mitarbeiter')).toBeVisible();
    await expect(page.getByTestId('planer-ressourcentyp-fahrzeug')).toBeVisible();
    await expect(page.getByTestId('planer-ressourcentyp-maschine')).toBeVisible();
    // Vorgabe ist "Alle": Mitarbeiter, Kolonnen, Fahrzeuge und Maschinen in einer Tafel.
    await expect(page.getByTestId('planer-ressourcentyp-alle')).toHaveAttribute('aria-checked', 'true');

    await page.screenshot({ path: path.join(AUSGABE, 'ms14-01-planer-typ-switcher.png'), fullPage: true });
  });

  test('Step 2: Switch to Fahrzeug view', async ({ page }, testInfo) => {
    await oeffnePlanerTafel(page, testInfo);
    await page.getByTestId('planer-ressourcentyp-fahrzeug').click();
    await expect(page.getByTestId('planer-ressourcentyp-fahrzeug')).toHaveAttribute('aria-checked', 'true');
    // Urlaub und Krankheit gibt es nur bei Menschen — bei Fahrzeugen fehlt der Einstieg.
    await expect(page.getByTestId('planer-fehlzeiten-oeffnen')).toHaveCount(0);
    await expect(page.getByRole('table').getByText('Sprinter Kastenwagen')).toBeVisible();
    await expect(page.getByRole('table').getByText('Kipper 7t')).toBeVisible();
    await expect(page.getByRole('table').getByText('Anna Schmitt')).toHaveCount(0);
    await page.screenshot({ path: path.join(AUSGABE, 'ms14-02-planer-fahrzeug-view.png'), fullPage: true });
  });

  test('Step 3: Switch to Maschine view', async ({ page }, testInfo) => {
    await oeffnePlanerTafel(page, testInfo);
    await page.getByTestId('planer-ressourcentyp-maschine').click();
    await expect(page.getByTestId('planer-ressourcentyp-maschine')).toHaveAttribute('aria-checked', 'true');
    await expect(page.getByRole('table').getByText('Bagger 1')).toBeVisible();
    await page.screenshot({ path: path.join(AUSGABE, 'ms14-03-planer-maschine-view.png'), fullPage: true });
  });

  test('Step 4: EinsatzDialog Haupt-Ressource selection', async ({ page }, testInfo) => {
    await oeffnePlanerTafel(page, testInfo);
    await page.getByTestId('planer-neuer-einsatz').click();
    await expect(page.getByTestId('einsatz-dialog')).toBeVisible();

    await expect(page.getByTestId('einsatz-haupttyp')).toBeVisible();
    await expect(page.getByTestId('einsatz-haupttyp-mitarbeiter')).toBeVisible();
    await expect(page.getByTestId('einsatz-haupttyp-fahrzeug')).toBeVisible();
    await expect(page.getByTestId('einsatz-haupttyp-maschine')).toBeVisible();

    await page.getByTestId('einsatz-haupttyp-fahrzeug').click();
    await expect(page.getByTestId('einsatz-haupttyp-fahrzeug')).toHaveAttribute('aria-checked', 'true');
    // Optionen eines nativen Select gelten für Playwright als versteckt — gezählt wird das Angebot.
    await expect(page.locator('select[data-testid="einsatz-ressource"] option[value="abababab-0000-4000-8000-000000000001"]')).toHaveCount(1);
    await expect(page.locator('select[data-testid="einsatz-ressource"] option[value="abababab-0000-4000-8000-000000000002"]')).toHaveCount(1);
    await expect(page.locator(`select[data-testid="einsatz-ressource"] option[value="${ANNA}"]`)).toHaveCount(0);
    await expect(page.getByTestId('einsatz-ressource-neu')).toContainText('+ Fahrzeug anlegen');
    await page.screenshot({ path: path.join(AUSGABE, 'ms14-04-einsatzdialog-fahrzeug.png'), fullPage: true });

    await page.getByTestId('einsatz-haupttyp-maschine').click();
    await expect(page.getByTestId('einsatz-haupttyp-maschine')).toHaveAttribute('aria-checked', 'true');
    await expect(page.locator('select[data-testid="einsatz-ressource"] option[value="bbbbbbbb-0000-4000-8000-000000000001"]')).toHaveCount(1);
    await expect(page.getByTestId('einsatz-ressource-neu')).toContainText('+ Maschine anlegen');
    await page.screenshot({ path: path.join(AUSGABE, 'ms14-05-einsatzdialog-maschine.png'), fullPage: true });

    await page.getByRole('button', { name: 'Abbrechen' }).click();
  });

  test('Step 5: Create new Fahrzeug via EinsatzDialog', async ({ page }, testInfo) => {
    await oeffnePlanerTafel(page, testInfo);
    await page.getByTestId('planer-neuer-einsatz').click();
    await page.getByTestId('einsatz-haupttyp-fahrzeug').click();
    await page.getByTestId('einsatz-ressource-neu').click();

    await expect(page.getByTestId('einsatz-ressource-name')).toBeVisible();
    await expect(page.getByTestId('einsatz-ressource-kennzeichen')).toBeVisible();
    await expect(page.getByTestId('einsatz-ressource-kategorie')).toBeVisible();
    await expect(page.getByTestId('einsatz-ressource-anlegen')).toBeVisible();

    await page.getByTestId('einsatz-ressource-name').fill('Test-Transporter');
    await page.getByTestId('einsatz-ressource-kennzeichen').fill('TS-TT 999');
    await page.getByTestId('einsatz-ressource-kategorie').fill('Transportfahrzeug');
    await page.getByTestId('einsatz-ressource-anlegen').click();

    await expect(page.getByTestId('einsatz-ressource')).toBeVisible();
    await page.screenshot({ path: path.join(AUSGABE, 'ms14-06-fahrzeug-angelegt.png'), fullPage: true });
    await page.getByRole('button', { name: 'Abbrechen' }).click();
  });

  test('Step 6: Create new Maschine via EinsatzDialog', async ({ page }, testInfo) => {
    await oeffnePlanerTafel(page, testInfo);
    await page.getByTestId('planer-neuer-einsatz').click();
    await page.getByTestId('einsatz-haupttyp-maschine').click();
    await page.getByTestId('einsatz-ressource-neu').click();

    await expect(page.getByTestId('einsatz-ressource-name')).toBeVisible();
    await expect(page.getByTestId('einsatz-ressource-kennzeichen')).toBeVisible();
    await expect(page.getByTestId('einsatz-ressource-kategorie')).not.toBeVisible();

    await page.getByTestId('einsatz-ressource-name').fill('Test-Bagger 2');
    await page.getByTestId('einsatz-ressource-kennzeichen').fill('BG-02');
    await page.getByTestId('einsatz-ressource-anlegen').click();

    await expect(page.getByTestId('einsatz-ressource')).toBeVisible();
    await page.screenshot({ path: path.join(AUSGABE, 'ms14-07-maschine-angelegt.png'), fullPage: true });
    await page.getByRole('button', { name: 'Abbrechen' }).click();
  });

  test('Step 7: Assign Fahrzeug to Einsatz', async ({ page }, testInfo) => {
    await oeffnePlanerTafel(page, testInfo);
    await page.getByTestId('planer-ressourcentyp-fahrzeug').click();

    // Zelle anklicken → Auftrag in der Bedienleiste wählen → Bestätigen.
    await page.getByTestId(`planer-zelle-${FAHRZEUG_SPRINTER}-${SPRINTER_FREI}`).click();
    await expect(page.getByTestId('planer-aktionsleiste').getByText('Auftrag fehlt')).toBeVisible();
    await page.getByTestId('planer-auftrag-waehlen').selectOption(AUFTRAG_NORD);
    await expect(page.getByTestId('planer-aktionsleiste').getByText(/Bereit zum Bestätigen/)).toBeVisible();
    await page.getByTestId('planer-bestaetigen').click();

    await expect(page.getByTestId(`planer-zelle-${FAHRZEUG_SPRINTER}-${SPRINTER_FREI}`).getByText('Baustelle Nord')).toBeVisible({ timeout: 5_000 });
    await page.screenshot({ path: path.join(AUSGABE, 'ms14-08-fahrzeug-einsatz-zugewiesen.png'), fullPage: true });
  });

  test('Step 8: Assign Maschine to Einsatz', async ({ page }, testInfo) => {
    await oeffnePlanerTafel(page, testInfo);
    await page.getByTestId('planer-ressourcentyp-maschine').click();

    await page.getByTestId(`planer-zelle-${MASCHINE_BAGGER}-${BAGGER_FREI}`).click();
    await page.getByTestId('planer-auftrag-waehlen').selectOption(AUFTRAG_SUED);
    await expect(page.getByTestId('planer-aktionsleiste').getByText(/Bereit zum Bestätigen/)).toBeVisible();
    await page.getByTestId('planer-bestaetigen').click();

    await expect(page.getByTestId(`planer-zelle-${MASCHINE_BAGGER}-${BAGGER_FREI}`).getByText('Baustelle Süd')).toBeVisible({ timeout: 5_000 });
    await page.screenshot({ path: path.join(AUSGABE, 'ms14-09-maschine-einsatz-zugewiesen.png'), fullPage: true });
  });
});