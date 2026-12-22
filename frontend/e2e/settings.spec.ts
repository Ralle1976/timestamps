/**
 * Settings page (admin only, project chromium-admin): page and navigation
 * entry, German validation message, minimum wage round trip, test mail
 * against the active mail server. Nothing stays changed.
 * Selectors: src/components/settings/MailSettingsCard.tsx (#smtp_host ...,
 * buttons "Speichern" / "Test-E-Mail senden", role=alert / role=status) and
 * src/components/settings/MindestlohnCard.tsx (#mindestlohn_eur).
 */
import { test, expect } from '@playwright/test';
import { haveSettingsAccount } from './testSetup';

test.skip(!haveSettingsAccount(), 'E2E_SETTINGS_EMAIL / E2E_SETTINGS_PASSWORD are not set');

const SERVER_HINWEIS = /Buchstaben, Ziffern/;
const MAIL_ANTWORT = /Test-E-Mail gesendet|Mailserver|Passwort|Verbindung|Adresse|Demo-Modus/;
const PRESET_ONBOARDING_DISMISSED_KEY = 'timestamps-preset-onboarding-ausgelassen';

test.describe('Einstellungen (Admin)', () => {
  test.beforeEach(async ({ page }) => {
    // Matches clicking "Später" in PresetOnboardingDialog; storageState does not persist sessionStorage.
    await page.addInitScript((key) => {
      try {
        sessionStorage.setItem(key, '1');
      } catch {
        // Ignore blocked sessionStorage.
      }
    }, PRESET_ONBOARDING_DISMISSED_KEY);
  });

  test('Seite und Navigationseintrag', async ({ page }) => {
    await page.goto('/einstellungen');
    await expect(page.getByRole('heading', { level: 1, name: 'Einstellungen' })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Einstellungen' })).toBeVisible();
    await expect(page.getByLabel('Server', { exact: true })).toBeVisible();
    await expect(page.getByLabel('Mindestlohn pro Stunde in EUR')).toBeVisible();
  });

  test('ungueltiger Servername zeigt einen deutschen Hinweis', async ({ page }) => {
    await page.goto('/einstellungen');
    const mailForm = page.locator('form').first();
    await mailForm.getByLabel('Server', { exact: true }).fill('hat leerzeichen');
    await mailForm.getByLabel('Benutzername').fill('nr@example.com');
    await mailForm.getByLabel('Absenderadresse').fill('timestamps@example.com');

    await mailForm.getByRole('button', { name: 'Speichern' }).click();

    const hinweis = mailForm.getByRole('alert');
    await expect(hinweis).toContainText(SERVER_HINWEIS);
    await expect(hinweis).not.toContainText('Request failed');
  });

  test('Mindestlohn speichern und zuruecksetzen', async ({ page }) => {
    await page.goto('/einstellungen');
    const lohnForm = page.locator('form').nth(1);
    const feld = lohnForm.getByLabel('Mindestlohn pro Stunde in EUR');
    const vorher = await feld.inputValue();

    await feld.fill('15,00');
    await lohnForm.getByRole('button', { name: 'Speichern' }).click();
    await expect(page.getByText('Wirksam: 15,00 EUR')).toBeVisible();

    await feld.fill(vorher);
    await lohnForm.getByRole('button', { name: 'Speichern' }).click();
    await expect(page.getByText('Wirksam: 15,00 EUR')).toHaveCount(0);
    await expect(feld).toHaveValue(vorher);
  });

  test('Test-E-Mail mit leerem Formular prueft den aktiven Mailserver', async ({ page }) => {
    await page.goto('/einstellungen');
    const mailForm = page.locator('form').first();
    test.skip((await mailForm.getByLabel('Server', { exact: true }).inputValue()) !== '', 'mail settings are stored');

    await mailForm.getByRole('button', { name: 'Test-E-Mail senden' }).click();

    const meldung = mailForm.getByRole('alert').or(mailForm.getByRole('status'));
    await expect(meldung).toContainText(MAIL_ANTWORT);
    await expect(meldung).not.toContainText('Request failed');
  });

  test('Design & Kunden-Branding: Preset wechseln, speichern und zuruecksetzen', async ({ page }) => {
    await page.goto('/einstellungen');

    const card = page.getByTestId('design-branding-card');
    await expect(card).toBeVisible();
    await expect(card.getByText('Design & Kunden-Branding')).toBeVisible();

    const smaragdPreset = page.getByTestId('theme-preset-buero_smaragd');
    const industriePreset = page.getByTestId('theme-preset-industrie_blau');
    const saveBtn = page.getByTestId('theme-save-btn');

    const readAccent = () =>
      page.evaluate(() =>
        getComputedStyle(document.documentElement).getPropertyValue('--zr-accent').trim().toUpperCase(),
      );

    if ((await smaragdPreset.getAttribute('aria-pressed')) !== 'true') {
      await smaragdPreset.click();
      await saveBtn.click();
      await expect(page.getByTestId('theme-preview-active-badge')).toHaveCount(0);
    }

    try {
      await industriePreset.click();
      await expect(industriePreset).toHaveAttribute('aria-pressed', 'true');
      await expect(page.getByTestId('theme-preview-active-badge')).toBeVisible();
      await expect.poll(readAccent).toMatch(/^#(1D4ED8|60A5FA)$/);

      await saveBtn.click();
      await expect(page.getByText('Design & Branding mandantenweit gespeichert.')).toBeVisible();
      await expect(page.getByTestId('theme-preview-active-badge')).toHaveCount(0);
      await expect.poll(readAccent).toMatch(/^#(1D4ED8|60A5FA)$/);
    } finally {
      await smaragdPreset.click();
      await expect(smaragdPreset).toHaveAttribute('aria-pressed', 'true');
      await saveBtn.click();
      await expect(page.getByTestId('theme-preview-active-badge')).toHaveCount(0);
      await expect.poll(readAccent).toMatch(/^#(047857|2EC492)$/);
    }
  });
});
