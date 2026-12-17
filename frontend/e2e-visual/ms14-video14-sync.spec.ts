/**
 * MS14 Video 14 Synchronization - Verifies Video 14 keyframes match real UI clicks
 */
import { test, expect } from '@playwright/test';
import path from 'node:path';
import { setupAuth, mockApi } from './ms14-api-fixtures';

const AUSGABE = path.join(process.cwd(), 'visual-proof');

test.describe('Video 14 Synchronization Check', () => {
  test.beforeEach(async ({ page }) => {
    await setupAuth(page);
    await mockApi(page);
  });

  test('Video 14 Keyframes: Verify all UI clicks match script', async ({ page }) => {
    // Frame 1: Planer opens with all resource lanes and the Urlaub/Fehlzeiten entry in the legend
    await page.goto('/planer');
    await expect(page.getByRole('heading', { name: /Ressourcenplaner/ })).toBeVisible();
    const mobilTafelTab = page.getByTestId('planer-mobile-ansicht-tafel');
    if (await mobilTafelTab.isVisible()) {
      await mobilTafelTab.click();
    }
    await expect(page.getByTestId('planer-fehlzeiten-oeffnen')).toBeVisible();
    await page.screenshot({ path: path.join(AUSGABE, 'video14-frame-01-planer-mitarbeiter.png'), fullPage: true });

    // Frame 2: Click "Fahrzeug" in Legende-Zeile
    await page.getByTestId('planer-ressourcentyp-fahrzeug').click();
    await page.screenshot({ path: path.join(AUSGABE, 'video14-frame-02-planer-fahrzeug.png'), fullPage: true });

    // Frame 3: Click "Neuer Einsatz" -> Dialog opens with Fahrzeug pre-selected
    await page.getByTestId('planer-neuer-einsatz').click();
    await page.screenshot({ path: path.join(AUSGABE, 'video14-frame-03-einsatzdialog-fahrzeug.png'), fullPage: true });

    // Frame 4: Click "+ Fahrzeug anlegen" -> Inline form opens
    await page.getByTestId('einsatz-ressource-neu').click();
    await page.screenshot({ path: path.join(AUSGABE, 'video14-frame-04-fahrzeug-form.png'), fullPage: true });

    // Frame 5: Fill form
    await page.getByTestId('einsatz-ressource-name').fill('Video14-LKW');
    await page.getByTestId('einsatz-ressource-kennzeichen').fill('TS-V14 01');
    await page.getByTestId('einsatz-ressource-kategorie').fill('Transportfahrzeug');
    await page.screenshot({ path: path.join(AUSGABE, 'video14-frame-05-fahrzeug-form-filled.png'), fullPage: true });

    // Frame 6: Click "Anlegen" -> Resource created and selected
    await page.getByTestId('einsatz-ressource-anlegen').click();
    await page.screenshot({ path: path.join(AUSGABE, 'video14-frame-06-fahrzeug-created.png'), fullPage: true });

    // Frame 7: Select Auftrag, Click "Einsatz anlegen"
    await page.getByTestId('einsatz-auftrag').selectOption('aaaaaaaa-0000-4000-8000-000000000001');
    await page.getByTestId('einsatz-speichern').click();
    await page.screenshot({ path: path.join(AUSGABE, 'video14-frame-07-einsatz-created.png'), fullPage: true });

    // Frame 8: Verify einsatz appears in board
    // Der neue Einsatz steht als Chip in der Zeile des neuen Fahrzeugs — nicht nur im Dock-Titel.
    const zeile = page.getByRole('row', { name: /Video14-LKW/ });
    await expect(zeile).toBeVisible({ timeout: 5_000 });
    await expect(zeile.locator('[data-testid^="planer-einsatz-"]')).toHaveCount(1);
    await page.screenshot({ path: path.join(AUSGABE, 'video14-frame-08-result.png'), fullPage: true });

    // Frame 9: Navigate to /ressourcen
    await page.goto('/planer/ressourcen');
    await page.screenshot({ path: path.join(AUSGABE, 'video14-frame-09-ressourcen-page.png'), fullPage: true });

    // Frame 10: Click "Fahrzeug" filter
    await page.getByTestId('ressourcen-typ-fahrzeug').click();
    await page.screenshot({ path: path.join(AUSGABE, 'video14-frame-10-ressourcen-fahrzeug.png'), fullPage: true });

    // Frame 11: Click "Ressource anlegen" -> Form opens
    await page.getByTestId('ressource-neu').click();
    await page.screenshot({ path: path.join(AUSGABE, 'video14-frame-11-ressource-form.png'), fullPage: true });

    // Frame 12: Fill and create another Fahrzeug
    await page.getByTestId('ressource-form-name').fill('Video14-Transporter');
    await page.getByTestId('ressource-form-kennzeichen').fill('TS-V14 02');
    await page.getByTestId('ressource-form-kategorie').fill('Pritschenwagen');
    await page.screenshot({ path: path.join(AUSGABE, 'video14-frame-12-ressource-form-filled.png'), fullPage: true });

    await page.getByTestId('ressource-form-anlegen').click();
    await page.screenshot({ path: path.join(AUSGABE, 'video14-frame-13-ressource-created.png'), fullPage: true });

    // Frame 14: Verify new vehicle in list
    await expect(page.getByText('Video14-Transporter').first()).toBeVisible();
    await page.screenshot({ path: path.join(AUSGABE, 'video14-frame-14-final.png'), fullPage: true });
  });
});