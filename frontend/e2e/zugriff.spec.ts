/**
 * The settings page is admin only: an employee gets neither the navigation
 * entry nor access (ProtectedRoute requiredRole="admin").
 * Selectors: src/layouts/Navigation.tsx, src/components/auth/ProtectedRoute.tsx.
 */
import { test, expect } from '@playwright/test';

test.describe('Einstellungen (Zugriff)', () => {
  test('Mitarbeiter sieht keinen Link und erhaelt kein Zugriff', async ({ page }) => {
    await page.goto('/dashboard');
    await expect(page.getByRole('link', { name: 'Einstellungen' })).toHaveCount(0);

    await page.goto('/einstellungen');
    await expect(page.getByRole('heading', { name: 'Zugriff verweigert' })).toBeVisible();
    await expect(page.locator('header')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Abmelden' })).toBeVisible();
    await expect(page.locator('#hauptinhalt')).not.toContainText('(/cockpit)');
    await expect(page.getByLabel('Server', { exact: true })).toHaveCount(0);
  });
});
