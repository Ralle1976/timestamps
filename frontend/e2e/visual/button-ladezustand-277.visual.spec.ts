/**
 * Visual-Proof & E2E-Regression für #277:
 * Button mit isLoading tauscht sein eigenes Symbol gegen den Spinner aus,
 * statt beide nebeneinander zu rendern und um 20 px zu springen.
 */
import { expect, test, type Page, type TestInfo } from '@playwright/test';
import path from 'node:path';

const SHOT_DIR =
  process.env.VISUAL_SHOT_DIR || path.join(process.cwd(), 'test-results', 'visual-277');

const ADMIN_USER = {
  id: '11111111-1111-1111-1111-111111111111',
  email: 'admin@demo.local',
  vorname: 'Admin',
  nachname: 'Demo',
  rolle: 'admin',
  tenant_id: '22222222-2222-2222-2222-222222222222',
  erfasst_eigene_zeit: false,
};

function shotPath(testInfo: TestInfo, name: string): string {
  const prefix = testInfo.project.name === 'desktop' ? 'desktop' : 'mobil';
  return path.join(SHOT_DIR, `${prefix}-${name}.png`);
}

function trackErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on('pageerror', (err) => errors.push(`pageerror: ${err.message}`));
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      errors.push(`console.error: ${msg.text()}`);
    }
  });
  return errors;
}

async function seedAdminSession(page: Page) {
  await page.addInitScript((user) => {
    localStorage.setItem('timestamps_access_token', 'visual-token');
    localStorage.setItem('timestamps_refresh_token', 'visual-refresh');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 })
    );
    localStorage.setItem('timestamps_color_mode', 'light');
  }, ADMIN_USER);
}

test('#277 Button mit isLoading tauscht Symbol gegen Spinner ohne Breitensprung', async ({
  page,
}, testInfo) => {
  const errors = trackErrors(page);
  await seedAdminSession(page);

  let releaseVerify: (() => void) | null = null;
  const verifyPending = new Promise<void>((resolve) => {
    releaseVerify = resolve;
  });

  await page.route('**/api/v1/**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(ADMIN_USER) })
  );
  await page.route('**/api/v1/auth/demo-status', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ demo_mode: false, reset_interval: null, shared_tenant_name: null }),
    })
  );
  await page.route('**/api/v1/branding*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ theme_preset: 'bau_orange', ui_variant: 'werkbank_klar' }),
    })
  );
  await page.route('**/api/v1/branchen/einstellungen', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ preset: 'bau_handwerk', flags: {}, ueberschrieben: {}, auswahl_offen: false }),
    })
  );
  await page.route('**/api/v1/hinweise/zaehler*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ungelesen: 0 }) })
  );
  await page.route('**/api/v1/zeiterfassung/server-zeit', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        server_utc: '2026-12-19T18:00:00Z',
        zeitzone: 'Europe/Berlin',
        lokale_zeit: '2026-12-19T19:00:00+01:00',
        wochentag: 'Samstag',
        sommerzeit: false,
        zeitzonen_kuerzel: 'MEZ',
        jahreszeit_label: 'Winterzeit (MEZ, UTC+1)',
        utc_offset_minuten: 60,
        zeitquelle_modus: 'system_ntp',
        zeitserver: 'ptbtime1.ptb.de',
        abgleich_ok: true,
      }),
    })
  );
  await page.route('**/api/v1/audit/health', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        total_entries: 42,
        valid_entries: 42,
        invalid_entries: 0,
        integrity_percentage: 100,
      }),
    })
  );
  await page.route('**/api/v1/audit/verfahrensdokumentation*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        dokument_typ: 'GoBD-Verfahrensdokumentation',
        generiert_am_utc: '2026-12-19T18:00:00Z',
        keine_rechtsberatung: 'Technische Systembeschreibung (keine Rechtsberatung).',
        mandant: {
          id: '22222222-2222-2222-2222-222222222222',
          name: 'Demo Bau GmbH',
          slug: 'demo-bau',
          branche_preset: 'bau_handwerk',
          aktive_mitarbeiter_nach_rolle: { admin: 1, mitarbeiter: 5 },
        },
        revisionssicherheit_gobd: {
          prinzip: 'append-only',
          hash_kette: 'SHA-256',
          export_formate: ['csv', 'zip'],
          audit_integritaet_live: {
            status: 'ok',
            total_entries: 42,
            valid_entries: 42,
            invalid_entries: 0,
            integrity_percentage: 100,
          },
          korrektur_frist_tage: 14,
        },
        arbeitszeit_und_compliance: {
          arbzg_auswertungszeitzone: 'Europe/Berlin',
          beginntag_prinzip: 'lokal',
          rundungsregel: 'keine',
          pausen_automatik: {
            aktiv: false,
            dauer_minuten: 30,
            platzierung: 'mitte',
            rechtsprechung_hinweis: '',
          },
        },
        offene_klaerungspunkte: [],
        open_source_mitarbeit: {
          projekt_url: '',
          hinweis: '',
        },
      }),
    })
  );
  await page.route('**/api/v1/audit/suche*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ gesamt: 0, von: null, bis: null, items: [] }),
    })
  );
  await page.route('**/api/v1/audit/forensik*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        von: '2026-12-12',
        bis: '2026-12-19',
        ereignisse: [],
        gesamt: 0,
        limit_erreicht: false,
        anzahl_nach_typ: {},
        anzahl_nach_anomalie: {},
        schwellen: {},
      }),
    })
  );
  await page.route('**/api/v1/audit/chain*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  );
  await page.route('**/api/v1/audit/verify-integrity', async (route) => {
    await verifyPending;
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        total_entries: 42,
        valid_entries: 42,
        invalid_entries: 0,
        integrity_percentage: 100,
        first_tampered_entry: null,
        check_timestamp: '2026-12-19T18:00:00Z',
        entries: [],
      }),
    });
  });

  await page.goto('/audit');

  const btn = page.getByRole('button', { name: 'Integrität prüfen' });
  await expect(btn).toBeVisible();
  await expect(btn).toBeEnabled();

  const ruhendBox = await btn.boundingBox();
  expect(ruhendBox).not.toBeNull();
  expect(await btn.locator('svg').count()).toBe(1);
  expect(await btn.locator('svg.animate-spin').count()).toBe(0);

  const karte = btn.locator('xpath=ancestor::div[contains(@class,"rounded-lg")][1]');
  await karte.screenshot({ path: shotPath(testInfo, '277-integritaet-ruhend') });

  // Klick startet die Verifikation (bleibt im Ladezustand bis releaseVerify)
  await btn.click();

  await expect(btn).toBeDisabled();
  await expect(btn.locator('svg.animate-spin')).toHaveCount(1);
  // Genau 1 SVG (Spinner), kein Doppelsymbol!
  await expect(btn.locator('svg')).toHaveCount(1);

  const ladendBox = await btn.boundingBox();
  expect(ladendBox).not.toBeNull();
  expect(Math.abs((ladendBox?.width ?? 0) - (ruhendBox?.width ?? 0))).toBeLessThan(0.5);

  await karte.screenshot({ path: shotPath(testInfo, '277-integritaet-ladend') });

  releaseVerify?.();

  await expect(btn).toBeEnabled();
  await expect(btn.locator('svg')).toHaveCount(1);
  await expect(btn.locator('svg.animate-spin')).toHaveCount(0);

  const danachBox = await btn.boundingBox();
  expect(danachBox).not.toBeNull();
  expect(Math.abs((danachBox?.width ?? 0) - (ruhendBox?.width ?? 0))).toBeLessThan(0.5);

  await karte.screenshot({ path: shotPath(testInfo, '277-integritaet-danach') });

  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth + 1
  );
  expect(overflow).toBe(false);
  expect(errors).toEqual([]);
});
