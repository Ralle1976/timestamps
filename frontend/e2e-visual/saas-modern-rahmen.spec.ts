/**
 * Geführter Ablauf zu #99 (Desktop und Smartphone, Hell und Dunkel): Die Admin wählt
 * unter /einstellungen das Modernes Glas-Studio, wechselt den Darstellungsmodus und
 * speichert. Die Glas-Flächen-Haarlinie darf dabei keine deklarierte Rahmenfarbe
 * ersetzen (Aktiv-Badge, Status-Hinweise, Schichtkanten); die neutrale Karten-Haarlinie
 * bleibt erhalten. Danach Schwesterseiten mit gespeicherter Glas-Sitzung.
 */
import { test, expect, type Page } from '@playwright/test';
import { ADMIN_USER, TENANT, installThemeMatrixMock } from './theme-matrix-mock';
import { rahmenUeberschrieben } from './rahmenfarben-guard';

test.use({ reducedMotion: 'reduce' });

// Haarlinie und Badge-Farbe des Farbschemas buero_smaragd (Messwerte aus dem Issue)
const HAARLINIE = { light: 'rgba(107, 133, 119, 0.38)', dark: 'rgba(255, 255, 255, 0.11)' } as const;
const BADGE = { light: 'rgba(4, 120, 87, 0.3)', dark: 'rgba(46, 196, 146, 0.3)' } as const;
const AKZENT = { light: 'rgb(4, 120, 87)', dark: 'rgb(46, 196, 146)' } as const;
// Routen mit Akzent-Kanten und Schichtkanten auf Glas-Flächen (Messung zum Originalstand)
const SCHWESTERN = [
  { pfad: '/auswertung', zeuge: '.bg-surface.border-l-primary-600' },
  { pfad: '/zeitkarten', zeuge: '.bg-surface.border-l-primary-600' },
  { pfad: '/hilfe', zeuge: '.bg-surface.zr-schichtkante-akzent' },
];

async function adminSitzung(page: Page, gespeichert: Record<string, unknown>) {
  await installThemeMatrixMock(page, ADMIN_USER, () => gespeichert);
  // Speichern landet im Mock, damit Speichern und Neuladen den echten Ablauf gehen
  await page.route('**/api/v1/**', async (route) => {
    const req = route.request();
    if (req.method() === 'PUT' && req.url().endsWith('/settings/branding')) {
      Object.assign(gespeichert, req.postDataJSON());
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(gespeichert) });
      return;
    }
    await route.fallback();
  });
  await page.addInitScript(({ u }) => {
    localStorage.setItem('timestamps_access_token', 'audit-token');
    localStorage.setItem('auth-storage', JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 }));
  }, { u: ADMIN_USER });
}

async function glasSitzung(page: Page, modus: string) {
  await adminSitzung(page, { ...GLAS });
  await page.addInitScript(({ b, m, t }) => {
    localStorage.setItem('timestamps_color_mode', m);
    localStorage.setItem(`timestamps_tenant_branding:${t}`, JSON.stringify(b));
  }, { b: GLAS, m: modus, t: TENANT });
}

const GLAS = { theme_preset: 'buero_smaragd', brand_accent_hex: null, brand_name_override: null, ui_variant: 'saas_modern' };

for (const modus of ['light', 'dark'] as const) {
  test(`Glas-Studio wählen, ${modus} speichern und neu laden: deklarierte Rahmen bleiben`, async ({ page }) => {
    const gespeichert: Record<string, unknown> = { ...GLAS, ui_variant: 'werkbank_klar' };
    await adminSitzung(page, gespeichert);
    await page.goto('/einstellungen', { waitUntil: 'domcontentloaded' });
    const karte = page.getByTestId('design-branding-card');
    await karte.waitFor({ state: 'visible' });
    const html = page.locator('html');
    await expect(html).toHaveAttribute('data-ui-variant', 'werkbank_klar');
    // Vor der Wahl (werkbank_klar) hat die Karte den Rahmen im Token-Farbton, ohne Haarlinie
    await expect(karte).not.toHaveCSS('border-top-color', HAARLINIE[modus]);

    await page.getByTestId(`theme-mode-${modus}`).click();
    await page.getByTestId('ui-variant-saas_modern').click();
    await expect(html).toHaveAttribute('data-ui-variant', 'saas_modern');
    await expect(html).toHaveAttribute('data-theme', modus);

    const badge = karte.getByText('Aktiv', { exact: true });
    await expect(badge).toHaveCSS('border-top-color', BADGE[modus]);
    await expect(karte).toHaveCSS('border-top-color', HAARLINIE[modus]);
    expect(await rahmenUeberschrieben(page), 'deklarierte Rahmenfarben /einstellungen').toEqual([]);

    const vorschau = page.getByTestId('theme-preview-active-badge');
    await expect(vorschau).toBeVisible();
    await page.getByTestId('theme-save-btn').click();
    await expect(vorschau).toHaveCount(0);
    expect(gespeichert.ui_variant).toBe('saas_modern');

    await page.reload({ waitUntil: 'domcontentloaded' });
    await karte.waitFor({ state: 'visible' });
    await expect(html).toHaveAttribute('data-ui-variant', 'saas_modern');
    await expect(badge).toHaveCSS('border-top-color', BADGE[modus]);
  });
}

test.describe('Gespeicherte Glas-Studio-Sitzung auf Schwesterseiten', () => {
  for (const modus of ['light', 'dark'] as const) {
    test(`deklarierte Rahmen bleiben (${modus})`, async ({ page }) => {
      await glasSitzung(page, modus);
      for (const { pfad, zeuge } of SCHWESTERN) {
        await page.goto(pfad, { waitUntil: 'domcontentloaded' });
        // Erst prüfen, wenn die Seite gerendert ist: ein leerer DOM wäre blind grün
        await page.locator(zeuge).first().waitFor({ state: 'visible' });
        await page.waitForLoadState('networkidle');
        expect(await rahmenUeberschrieben(page), pfad).toEqual([]);
      }
    });

    test(`Hover-Rahmen auf Glas-Flächen (${modus})`, async ({ page }) => {
      await glasSitzung(page, modus);
      await page.goto('/einstellungen', { waitUntil: 'domcontentloaded' });
      await page.getByTestId('design-branding-card').waitFor({ state: 'visible' });
      // Der Wächter misst nur den Ruhezustand: Probe-Kachel im geladenen Stylesheet,
      // neutraler Rahmen plus Hover-Akzent (wie CockpitPage- und VR-Portal-Kacheln)
      await page.evaluate(() => {
        const kachel = document.createElement('a');
        kachel.id = 'rahmen-probe';
        kachel.className = 'inline-flex rounded-lg border border-ink-border bg-surface px-4 py-3 hover:border-primary-600';
        kachel.textContent = 'Probe';
        document.querySelector('main')!.appendChild(kachel);
      });
      const probe = page.locator('#rahmen-probe');
      await expect(probe).toHaveCSS('border-top-color', HAARLINIE[modus]);
      await probe.hover();
      await expect(probe).toHaveCSS('border-top-color', AKZENT[modus]);
    });
  }
});
