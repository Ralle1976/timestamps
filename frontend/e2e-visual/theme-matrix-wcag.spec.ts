/**
 * Regression Guard (Wave 5D): prüft kritische Theme-Varianten-, Farbpreset- und
 * Hell/Dunkel-Kombinationen über Hauptansichten hinweg auf 0 WCAG-Kontrastverstöße
 * sowie 0 ungeschützte Hell-Pastell-Flächen im Dark-/Graphite-Modus.
 * Unter saas_modern zusätzlich der Rahmen-Guard (#99): deklarierte Rahmenfarben bleiben.
 */
import { test, expect } from '@playwright/test';
import { a11yRuleVerstoesse } from './a11y-rules-guard';
import { kontrastVerstoesse } from './kontrast-audit';
import { rahmenUeberschrieben } from './rahmenfarben-guard';
import { ADMIN_USER, MA_USER, TENANT, installThemeMatrixMock } from './theme-matrix-mock';

const MATRIX_SLICE = [
  { ui_variant: 'werkbank_klar', theme_preset: 'buero_smaragd', colorMode: 'light' },
  { ui_variant: 'werkbank_klar', theme_preset: 'buero_smaragd', colorMode: 'dark' },
  { ui_variant: 'saas_modern', theme_preset: 'buero_smaragd', colorMode: 'light' },
  { ui_variant: 'saas_modern', theme_preset: 'industrie_blau', colorMode: 'dark' },
  { ui_variant: 'leitstand_kompakt', theme_preset: 'bau_orange', colorMode: 'light' },
  { ui_variant: 'kontrast_barrierefrei', theme_preset: 'obsidian_gold', colorMode: 'dark' },
  { ui_variant: 'brushed_graphite', theme_preset: 'buero_smaragd', colorMode: 'dark' },
  { ui_variant: 'brushed_graphite', theme_preset: 'bau_orange', colorMode: 'dark' },
] as const;

test.describe('Theme Matrix WCAG Regression Gate (Wave 5D)', () => {
  test.use({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' });

  for (const combo of MATRIX_SLICE) {
    test(`${combo.ui_variant} × ${combo.theme_preset} (${combo.colorMode}) hält 0 WCAG-Kontrastverstöße`, async ({ browser }) => {
      test.setTimeout(60_000);
      const activeBranding: Record<string, unknown> = {
        theme_preset: combo.theme_preset,
        brand_accent_hex: null,
        brand_name_override: null,
        ui_variant: combo.ui_variant,
      };

      const adminCtx = await browser.newContext({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block', reducedMotion: 'reduce' });
      const adminPage = await adminCtx.newPage();
      await installThemeMatrixMock(adminPage, ADMIN_USER, () => activeBranding);
      await adminPage.addInitScript(({ u, b, m, t }) => {
        localStorage.setItem('timestamps_access_token', 'audit-token');
        localStorage.setItem('auth-storage', JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 }));
        localStorage.setItem('timestamps_color_mode', m);
        localStorage.setItem(`timestamps_tenant_branding:${t}`, JSON.stringify(b));
      }, { u: ADMIN_USER, b: activeBranding, m: combo.colorMode, t: TENANT });

      const maCtx = await browser.newContext({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block', reducedMotion: 'reduce' });
      const maPage = await maCtx.newPage();
      await installThemeMatrixMock(maPage, MA_USER, () => activeBranding);
      await maPage.addInitScript(({ u, b, m, t }) => {
        localStorage.setItem('timestamps_access_token', 'audit-token');
        localStorage.setItem('auth-storage', JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 }));
        localStorage.setItem('timestamps_color_mode', m);
        localStorage.setItem(`timestamps_tenant_branding:${t}`, JSON.stringify(b));
      }, { u: MA_USER, b: activeBranding, m: combo.colorMode, t: TENANT });

      try {
        await adminPage.goto('/einstellungen', { waitUntil: 'domcontentloaded' });
        await adminPage.getByTestId('design-branding-card').waitFor({ state: 'visible' });
        await adminPage.locator('[data-testid="zeitquelle-test-btn"]:not(:disabled)').waitFor({ state: 'visible', timeout: 2000 }).catch(() => {});
        expect(await kontrastVerstoesse(adminPage, 'header'), 'header').toEqual([]);
        expect(await kontrastVerstoesse(adminPage, '[data-testid="design-branding-card"]'), 'design card').toEqual([]);
        expect(await rahmenUeberschrieben(adminPage), '/einstellungen').toEqual([]);
        expect(await a11yRuleVerstoesse(adminPage, 'main'), '/einstellungen a11y').toEqual([]);

        await adminPage.goto('/kalender?ansicht=matrix', { waitUntil: 'domcontentloaded' });
        await adminPage.locator('table').getByText('Max Mustermann').first().waitFor({ state: 'visible' });
        expect(await kontrastVerstoesse(adminPage, 'main'), '/kalender').toEqual([]);
        expect(await rahmenUeberschrieben(adminPage), '/kalender').toEqual([]);

        await adminPage.goto('/auswertung', { waitUntil: 'domcontentloaded' });
        await adminPage.getByTestId('analytics-tab-uebersicht').waitFor({ state: 'visible' });
        await adminPage.getByTestId('analytics-tab-uebersicht').click();
        await adminPage.locator('table').getByText('Erika Beispiel').first().waitFor({ state: 'visible' });
        expect(await kontrastVerstoesse(adminPage, 'main'), '/auswertung').toEqual([]);
        expect(await rahmenUeberschrieben(adminPage), '/auswertung').toEqual([]);
        expect(await a11yRuleVerstoesse(adminPage, 'main'), '/auswertung a11y').toEqual([]);

        await maPage.goto('/dashboard', { waitUntil: 'domcontentloaded' });
        await maPage.getByTestId('assigned-erfassungsmodus-banner').waitFor({ state: 'visible' });
        expect(await kontrastVerstoesse(maPage, 'body'), '/dashboard').toEqual([]);
        expect(await rahmenUeberschrieben(maPage), '/dashboard').toEqual([]);
      } finally {
        await adminCtx.close();
        await maCtx.close();
      }
    });
  }
});
