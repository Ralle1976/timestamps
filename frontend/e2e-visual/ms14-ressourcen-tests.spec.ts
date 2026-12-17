/**
 * MS14 Ressourcen Tests - Resource Type Selection in /planer/ressourcen
 */
import { test, expect } from '@playwright/test';
import path from 'node:path';
import { setupAuth, mockApi } from './ms14-api-fixtures';

const AUSGABE = path.join(process.cwd(), 'visual-proof');

test.describe('Resource Type Selection - Ressourcen (/planer/ressourcen)', () => {
  test.beforeEach(async ({ page }) => {
    await setupAuth(page);
    await mockApi(page);
  });

  test('Step 9: Open Ressourcen page and verify Type Filter', async ({ page }) => {
    await page.goto('/planer/ressourcen');
    await expect(page.getByRole('heading', { name: /Ressourcen/ })).toBeVisible({ timeout: 10_000 });

    const typeFilter = page.getByTestId('ressourcen-typ');
    await expect(typeFilter).toBeVisible();
    await expect(page.getByTestId('ressourcen-typ-alle')).toBeVisible();
    await expect(page.getByTestId('ressourcen-typ-mitarbeiter')).toBeVisible();
    await expect(page.getByTestId('ressourcen-typ-fahrzeug')).toBeVisible();
    await expect(page.getByTestId('ressourcen-typ-maschine')).toBeVisible();
    await expect(page.getByTestId('ressourcen-typ-extern')).toBeVisible();
    await expect(page.getByTestId('ressourcen-typ-alle')).toHaveAttribute('aria-checked', 'true');

    await page.screenshot({ path: path.join(AUSGABE, 'ms14-10-ressourcen-typ-filter.png'), fullPage: true });
  });

  test('Step 10: Filter by Fahrzeug', async ({ page }) => {
    await page.goto('/planer/ressourcen');
    await page.getByTestId('ressourcen-typ-fahrzeug').click();
    await expect(page.getByTestId('ressourcen-typ-fahrzeug')).toHaveAttribute('aria-checked', 'true');

    await expect(page.getByTestId('ressource-zeile-abababab-0000-4000-8000-000000000001')).toBeVisible();
    await expect(page.getByTestId('ressource-name-abababab-0000-4000-8000-000000000001')).toContainText('Sprinter Kastenwagen');
    await expect(page.locator('td').filter({ hasText: 'TS-BA 123' })).toBeVisible();
    await expect(page.locator('td').filter({ hasText: 'Transportfahrzeug' })).toBeVisible();

    await expect(page.getByTestId('ressource-zeile-abababab-0000-4000-8000-000000000002')).toBeVisible();
    await expect(page.getByTestId('ressource-name-abababab-0000-4000-8000-000000000002')).toContainText('Kipper 7t');
    await expect(page.locator('td').filter({ hasText: 'TS-BA 456' })).toBeVisible();
    await expect(page.locator('td').filter({ hasText: 'Kipper' })).toBeVisible();

    await page.screenshot({ path: path.join(AUSGABE, 'ms14-11-ressourcen-fahrzeug-filter.png'), fullPage: true });
  });

  test('Step 11: Filter by Maschine', async ({ page }) => {
    await page.goto('/planer/ressourcen');
    await page.getByTestId('ressourcen-typ-maschine').click();
    await expect(page.getByTestId('ressourcen-typ-maschine')).toHaveAttribute('aria-checked', 'true');

    await expect(page.getByTestId('ressource-zeile-bbbbbbbb-0000-4000-8000-000000000001')).toBeVisible();
    await expect(page.getByTestId('ressource-name-bbbbbbbb-0000-4000-8000-000000000001')).toContainText('Bagger 1');
    await expect(page.locator('td').filter({ hasText: 'BG-01' })).toBeVisible();

    await page.screenshot({ path: path.join(AUSGABE, 'ms14-12-ressourcen-maschine-filter.png'), fullPage: true });
  });

  test('Step 12: Create new Fahrzeug via RessourceAnlegenForm', async ({ page }) => {
    await page.goto('/planer/ressourcen');
    await page.getByTestId('ressource-neu').click();

    await expect(page.getByTestId('ressource-form-typ')).toBeVisible();
    await expect(page.getByTestId('ressource-form-typ-fahrzeug')).toBeVisible();
    await expect(page.getByTestId('ressource-form-typ-maschine')).toBeVisible();
    await expect(page.getByTestId('ressource-form-typ-extern')).toBeVisible();
    await expect(page.getByTestId('ressource-form-typ-fahrzeug')).toHaveAttribute('aria-checked', 'true');

    await page.getByTestId('ressource-form-name').fill('Neuer LKW');
    await page.getByTestId('ressource-form-kennzeichen').fill('TS-NL 777');
    await page.getByTestId('ressource-form-kategorie').fill('Kipper');
    await page.getByTestId('ressource-form-anlegen').click();

    await expect(page.getByText('Neuer LKW')).toBeVisible({ timeout: 5_000 });
    await page.screenshot({ path: path.join(AUSGABE, 'ms14-13-fahrzeug-ressourcen-seite.png'), fullPage: true });
  });

  test('Step 13: Create new Maschine via RessourceAnlegenForm', async ({ page }) => {
    await page.goto('/planer/ressourcen');
    await page.getByTestId('ressource-neu').click();
    await page.getByTestId('ressource-form-typ-maschine').click();
    await expect(page.getByTestId('ressource-form-typ-maschine')).toHaveAttribute('aria-checked', 'true');

    await page.getByTestId('ressource-form-name').fill('Neuer Radlader');
    await page.getByTestId('ressource-form-kennzeichen').fill('RL-05');
    await expect(page.getByTestId('ressource-form-qualifikation')).toBeVisible();
    await page.getByTestId('ressource-form-anlegen').click();

    await expect(page.getByText('Neuer Radlader')).toBeVisible({ timeout: 5_000 });
    await page.screenshot({ path: path.join(AUSGABE, 'ms14-14-maschine-ressourcen-seite.png'), fullPage: true });
  });

  test('Step 14: Verify RessourceStammdatenForm for Fahrzeug', async ({ page }) => {
    await page.goto('/planer/ressourcen');
    await page.getByTestId('ressourcen-typ-fahrzeug').click();
    await page.getByTestId('ressource-zeile-abababab-0000-4000-8000-000000000001').click();

    await expect(page.getByRole('heading', { name: /Sprinter Kastenwagen · Stammdaten/ })).toBeVisible();
    await expect(page.getByLabel('Kennzeichen')).toBeVisible();
    await expect(page.getByLabel('Kategorie')).toBeVisible();
    await expect(page.getByLabel('Kennzeichen')).toHaveValue('TS-BA 123');
    await expect(page.getByLabel('Kategorie')).toHaveValue('Transportfahrzeug');

    await page.screenshot({ path: path.join(AUSGABE, 'ms14-15-fahrzeug-stammdaten.png'), fullPage: true });
  });

  test('Step 15: Verify RessourceStammdatenForm for Maschine', async ({ page }) => {
    await page.goto('/planer/ressourcen');
    await page.getByTestId('ressourcen-typ-maschine').click();
    await page.getByTestId('ressource-zeile-bbbbbbbb-0000-4000-8000-000000000001').click();

    await expect(page.getByRole('heading', { name: /Bagger 1 · Stammdaten/ })).toBeVisible();
    await expect(page.getByLabel('Kennzeichen / Inventar')).toBeVisible();
    await expect(page.getByLabel('Kategorie')).not.toBeVisible();
    await expect(page.getByLabel('Kennzeichen / Inventar')).toHaveValue('BG-01');

    await page.screenshot({ path: path.join(AUSGABE, 'ms14-16-maschine-stammdaten.png'), fullPage: true });
  });
});