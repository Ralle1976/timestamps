/**
 * Password-reset journey (public pages, no credentials needed).
 * Selectors verified against src/pages/PasswortForgotPage.tsx (#email,
 * button "Link anfordern", generic success message) and
 * PasswortResetPage.tsx ("Ungültiger oder abgelaufener Link" when the
 * ?token= query param is missing).
 */
import { test, expect } from '@playwright/test';

test.describe('Passwort-Reset', () => {
  test('passwort-vergessen: generische Erfolgsmeldung, kein Enumeration-Hinweis', async ({
    page,
  }) => {
    await page.goto('/passwort-vergessen');

    // Address that certainly does not exist — the contract requires the
    // SAME generic response as for registered addresses (no user enumeration).
    await page
      .getByLabel('E-Mail')
      .fill(`e2e-nonexistent-${Date.now()}@example.invalid`);
    await page.getByRole('button', { name: 'Link anfordern' }).click();

    await expect(
      page.getByText(/Sofern die E-Mail-Adresse registriert ist/)
    ).toBeVisible();
    // No error alert: unknown address must not be distinguishable
    await expect(page.getByRole('alert')).toHaveCount(0);
  });

  test('passwort-reset ohne Token: Ungueltiger-Link-Hinweis', async ({ page }) => {
    await page.goto('/passwort-reset');
    await expect(page.getByText('Ungültiger oder abgelaufener Link')).toBeVisible();
    await expect(
      page.getByRole('link', { name: 'Neuen Link anfordern' })
    ).toBeVisible();
  });
});
