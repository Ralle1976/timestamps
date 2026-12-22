/**
 * Visual-Proof & WCAG 2.2 SC 2.5.8 target-size gate for #294.
 *
 * Verifies on Desktop (1440x900) and Mobile (390x844) that all controls
 * called out in #294 (and its comment) measure >= 24x24 CSS px:
 * - /monatsabschluss: "Stundenlohn", "Zeitkarte öffnen", "Wie funktioniert dieser Bereich?", blocker pills, checkboxes
 * - /einstellungen: "Wie funktioniert dieser Bereich?", "Branche & Module", "Amtliche BMF-Quelle",
 *   GPS sliders & checkboxes, MFA policy checkboxes
 * - /audit: #forensik-nur-anomalien
 * - /zeitmodelle: ZeitmodellForm checkboxes
 * - /passwort: "Wie funktioniert dieser Bereich?", PushAlertSettingsCard checkboxes
 * - /time-tracking, /dashboard, /antraege, /cockpit: "Wie funktioniert dieser Bereich?"
 */
import { expect, test, type Page, type TestInfo } from '@playwright/test';
import path from 'node:path';
import { targetSizeVerstoesse } from '../../e2e-visual/a11y-rules-guard';
import { ADMIN_USER, MA_USER, TENANT, installThemeMatrixMock } from '../../e2e-visual/theme-matrix-mock';
import { KPI } from '../../e2e-visual/ms11-fixtures';

const SHOT_DIR = process.env.VISUAL_SHOT_DIR || path.join(process.cwd(), 'test-results', 'visual-294');

function shotPath(testInfo: TestInfo, name: string): string {
  const prefix = testInfo.project.name === 'desktop' ? 'desktop' : 'mobil';
  return path.join(SHOT_DIR, `${prefix}-${name}.png`);
}

async function applyRequestedViewport(page: Page, testInfo: TestInfo): Promise<void> {
  if (testInfo.project.name === 'mobil') {
    await page.setViewportSize({ width: 390, height: 844 });
  } else {
    await page.setViewportSize({ width: 1440, height: 900 });
  }
}

async function seedSession(page: Page, user: typeof ADMIN_USER | typeof MA_USER): Promise<void> {
  await page.addInitScript(
    ({ u, t }) => {
      localStorage.setItem('timestamps_access_token', 'visual-294-token');
      localStorage.setItem('timestamps_refresh_token', 'visual-294-refresh');
      localStorage.setItem(
        'auth-storage',
        JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 })
      );
      localStorage.setItem('timestamps_color_mode', 'light');
      localStorage.setItem('timestamps_demo_tour_seen_app_v1', '1');
      localStorage.setItem(
        `timestamps_tenant_branding:${t}`,
        JSON.stringify({ theme_preset: 'buero_smaragd', ui_variant: 'werkbank_klar' })
      );
    },
    { u: user, t: TENANT }
  );
}

async function installExtendedMock(
  page: Page,
  user: typeof ADMIN_USER | typeof MA_USER
): Promise<void> {
  const branding = { theme_preset: 'buero_smaragd', ui_variant: 'werkbank_klar' };
  await installThemeMatrixMock(page, user, () => branding);

  // Override / add endpoints required by #294 pages
  await page.route('**/api/v1/monatsabschluesse/**', async (route) => {
    const pfad = new URL(route.request().url()).pathname;
    if (pfad.endsWith('/periode-cockpit')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          jahr: 2026,
          monat: 12,
          festgehalt_schutz_anzahl: 0,
          retro_deltas: [],
          zeilen: [
            {
              user_id: MA_USER.id,
              name: 'Lukas Becker',
              personalnummer: '1001',
              stufe: 'mitarbeiter',
              periode_status: 'OPEN',
              ist_festgehalt: false,
              employment_type: 'vollzeit',
              arbzg_bestaetigt: false,
              r8_blocker_count: 1,
              r8_blocker_codes: ['OFFENE_KORREKTUREN'],
            },
          ],
        }),
      });
    }
    if (pfad.endsWith('/status')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          jahr: 2026,
          monate: [{ jahr: 2026, monat: 12, stufe: 'keine', festgeschrieben: false }],
        }),
      });
    }
    return route.fulfill({ status: 200, contentType: 'application/json', body: '[]' });
  });

  await page.route('**/api/v1/vma/aktualitaet**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        status: 'standard',
        bezugsdatum: '2026-12-19',
        bezugsjahr: 2026,
        bestaetigt: false,
        geladen: true,
        veraltet: false,
        warnung: 'Bitte prüfen.',
        hinweis: '',
        stand_jahr: 2026,
        bmf_schreiben_datum: '2025-12-05',
        stand_datum: '2026-01-01',
        gueltig_ab: '2026-01-01',
        quelle_url: 'https://www.bundesfinanzministerium.de/example',
        quelle_hinweis: 'Standard',
        quelle_typ: 'fixture',
        kennung: '2026-01',
        pruefsumme: 'abc123',
        bestaetigt_am: null,
        bestaetigt_von: null,
        jahre: [],
        abschnitte: [{ status: 'standard', kennung: '2026-01' }],
        fallback: false,
      }),
    })
  );

  await page.route('**/api/v1/aussendienst/vma-pauschalen**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        bmf_aktualitaet: {
          status: 'standard',
          bezugsdatum: '2026-12-19',
          bezugsjahr: 2026,
          bestaetigt: false,
          geladen: true,
          veraltet: false,
          warnung: 'Bitte prüfen.',
          hinweis: '',
          stand_jahr: 2026,
          bmf_schreiben_datum: '2025-12-05',
          stand_datum: '2026-01-01',
          gueltig_ab: '2026-01-01',
          quelle_url: 'https://www.bundesfinanzministerium.de/example',
          quelle_hinweis: 'Standard',
          quelle_typ: 'fixture',
          kennung: '2026-01',
          pruefsumme: 'abc123',
          bestaetigt_am: null,
          bestaetigt_von: null,
          jahre: [],
          abschnitte: [{ status: 'standard', kennung: '2026-01' }],
          fallback: false,
        },
        version: {
          kennung: '2026-01',
          gueltig_ab: '2026-01-01',
          stand_datum: '2026-01-01',
          quelle_hinweis: 'Standard',
          quelle_url: 'https://www.bundesfinanzministerium.de/example',
          quelle_typ: 'fixture',
          pruefsumme: 'abc123',
          importiert_am: null,
          ist_standard: true,
        },
        pauschalen: [],
        versionen: [],
        bestaetigungen: [],
        quelle_konfiguriert: true,
      }),
    })
  );

  await page.route('**/api/v1/notifications/preferences**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        preferred_locale: 'de',
        notify_target_reached: true,
        notify_arbzg_warning: true,
        notify_forgot_clockout: false,
        notify_forgot_clockout_hours: 11,
      }),
    })
  );

  await page.route('**/api/v1/notifications/vapid-public-key**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ public_key: '', configured: false }),
    })
  );

  await page.route('**/api/v1/zeitmodelle**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  );
  await page.route('**/api/v1/regeln/templates**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ templates: [], matrix_pairs_count: 45 }),
    })
  );
  await page.route('**/api/v1/regeln/simulate**', (route) =>
    route.fulfill({
      status: 400,
      contentType: 'application/json',
      body: JSON.stringify({ detail: { code: 'RULE_CONFLICT', conflicts: [] } }),
    })
  );

  await page.route('**/api/v1/settings/aussendienst**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ aussendienst_pro_aktiv: true, presets: [] }),
    })
  );

  await page.route('**/api/v1/cockpit/kpi**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(KPI) })
  );

  await page.route('**/api/v1/audit/health**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ total_entries: 0, valid_entries: 0, invalid_entries: 0, integrity_percentage: 100 }),
    })
  );
  await page.route('**/api/v1/audit/verify-integrity**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        tenant_id: TENANT,
        total_entries: 0,
        valid_entries: 0,
        invalid_entries: 0,
        integrity_percentage: 100,
        first_tampered_entry: null,
        check_timestamp: '2026-12-19T20:00:00Z',
        entries: [],
      }),
    })
  );
  await page.route('**/api/v1/audit/chain**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  );
  await page.route('**/api/v1/audit/suche**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ gesamt: 0, von: null, bis: null, items: [] }),
    })
  );
  await page.route('**/api/v1/antraege**', (route) => {
    const pfad = new URL(route.request().url()).pathname;
    if (pfad.endsWith('/vorschau-tage')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ arbeitstage: 1, wochenenden: 0, feiertage: 0, hinweise: [] }),
      });
    }
    return route.fulfill({ status: 200, contentType: 'application/json', body: '[]' });
  });
  await page.route('**/api/v1/audit/forensik**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        von: '2026-12-01',
        bis: '2026-12-19',
        gesamt: 0,
        limit_erreicht: false,
        anzahl_nach_typ: {},
        anzahl_nach_anomalie: {},
        schwellen: {},
        ereignisse: [],
      }),
    })
  );
  await page.route('**/api/v1/audit/verfahrensdokumentation**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        dokument_typ: 'GoBD_Verfahrensdokumentation',
        generiert_am_utc: '2026-12-19T20:00:00Z',
        keine_rechtsberatung: 'Hinweis: Keine Rechtsberatung.',
        mandant: {
          id: TENANT,
          name: 'Demo GmbH',
          slug: 'demo',
          branche_preset: 'bau_handwerk',
          aktive_mitarbeiter_nach_rolle: { admin: 1 },
        },
        revisionssicherheit_gobd: {
          prinzip: 'append_only',
          hash_kette: 'sha256_v2',
          export_formate: ['csv'],
          audit_integritaet_live: {
            status: 'ok',
            total_entries: 0,
            valid_entries: 0,
            invalid_entries: 0,
            integrity_percentage: 100,
          },
          korrektur_frist_tage: 14,
        },
        arbeitszeit_und_compliance: {
          arbzg_auswertungszeitzone: 'Europe/Berlin',
          beginntag_prinzip: 'beginntag',
          rundungsregel: '15min',
          pausen_automatik: {
            aktiv: false,
            dauer_minuten: 30,
            platzierung: 'ende',
            rechtsprechung_hinweis: '',
          },
        },
        offene_klaerungspunkte: [],
        open_source_mitarbeit: { projekt_url: '', hinweis: '' },
      }),
    })
  );
}

async function expectBoxAtLeast(page: Page, selector: string, minH = 24, minW = 24) {
  const el = page.locator(selector).first();
  await expect(el).toBeVisible({ timeout: 10_000 });
  await el.scrollIntoViewIfNeeded();
  const box = await el.boundingBox();
  expect(box, `missing bounding box for ${selector}`).not.toBeNull();
  expect(box!.height, `${selector} height ${box!.height} < ${minH}`).toBeGreaterThanOrEqual(minH);
  expect(box!.width, `${selector} width ${box!.width} < ${minW}`).toBeGreaterThanOrEqual(minW);
  return { width: Math.round(box!.width), height: Math.round(box!.height) };
}

test('#294 Admin pages satisfy >=24px target size on Desktop & Mobile', async ({ page }, testInfo) => {
  await applyRequestedViewport(page, testInfo);
  await seedSession(page, ADMIN_USER);
  await installExtendedMock(page, ADMIN_USER);

  // /monatsabschluss
  await page.goto('/monatsabschluss', { waitUntil: 'domcontentloaded' });
  const guideBtn = page.getByRole('button', { name: /Wie funktioniert dieser Bereich\?/i });
  await expect(guideBtn).toBeVisible();
  const guideBox = await guideBtn.boundingBox();
  expect(guideBox!.height).toBeGreaterThanOrEqual(24);

  const stundenlohnBtn = page.getByRole('button', { name: 'Stundenlohn' }).first();
  await stundenlohnBtn.scrollIntoViewIfNeeded();
  await expect(stundenlohnBtn).toBeVisible();
  const slBox = await stundenlohnBtn.boundingBox();
  expect(slBox!.height).toBeGreaterThanOrEqual(24);
  expect(slBox!.width).toBeGreaterThanOrEqual(24);

  const zeitkarteLink = page.getByRole('link', { name: 'Zeitkarte öffnen' }).first();
  await expect(zeitkarteLink).toBeVisible();
  const zkBox = await zeitkarteLink.boundingBox();
  expect(zkBox!.height).toBeGreaterThanOrEqual(24);
  expect(zkBox!.width).toBeGreaterThanOrEqual(24);

  const monatsSmall = await targetSizeVerstoesse(page, 'main', 24);
  console.log(
    `[MEASURE ${testInfo.project.name}] /monatsabschluss guide=${Math.round(guideBox!.width)}x${Math.round(guideBox!.height)} stundenlohn=${Math.round(slBox!.width)}x${Math.round(slBox!.height)} zeitkarte=${Math.round(zkBox!.width)}x${Math.round(zkBox!.height)} small=${JSON.stringify(monatsSmall)}`
  );
  expect(monatsSmall, '/monatsabschluss small targets').toEqual([]);
  await page.screenshot({ path: shotPath(testInfo, 'monatsabschluss'), fullPage: true });

  // /einstellungen
  await page.goto('/einstellungen', { waitUntil: 'domcontentloaded' });
  await page.getByTestId('gps-settings-card').waitFor({ state: 'visible' });
  const gGuide = await expectBoxAtLeast(page, 'button:has-text("Wie funktioniert dieser Bereich?")');
  const gGreen = await expectBoxAtLeast(page, '#gps-green-m-slider');
  const gYellow = await expectBoxAtLeast(page, '#gps-yellow-m-slider');
  const gBranch = await expectBoxAtLeast(page, 'p a[href="/einstellungen/branchen"]:has-text("Branche & Module")');
  const gMfaCb = await expectBoxAtLeast(page, 'label:has-text("2FA-Pflicht aktiv") input[type="checkbox"]');
  const gVisCb = await expectBoxAtLeast(page, '[data-testid="gps-vis-gps_sichtbar_admin"]');
  const bmfLink = page.locator('[data-testid="bmf-quelle-link"]').first();
  let gBmf: { width: number; height: number } | null = null;
  if (await bmfLink.count()) {
    gBmf = await expectBoxAtLeast(page, '[data-testid="bmf-quelle-link"]');
  }
  const einstSmall = await targetSizeVerstoesse(page, 'main', 24);
  console.log(
    `[MEASURE ${testInfo.project.name}] /einstellungen guide=${gGuide.width}x${gGuide.height} greenSlider=${gGreen.width}x${gGreen.height} yellowSlider=${gYellow.width}x${gYellow.height} branchen=${gBranch.width}x${gBranch.height} mfaCb=${gMfaCb.width}x${gMfaCb.height} visCb=${gVisCb.width}x${gVisCb.height} bmf=${JSON.stringify(gBmf)} small=${JSON.stringify(einstSmall)}`
  );
  await page.locator('[data-testid="gps-settings-card"]').scrollIntoViewIfNeeded();
  await page.screenshot({ path: shotPath(testInfo, 'einstellungen-gps'), fullPage: false });
  expect(einstSmall, '/einstellungen small targets').toEqual([]);

  // /audit
  await page.goto('/audit', { waitUntil: 'domcontentloaded' });
  await expect(page.getByRole('heading', { name: /Audit & Integrität/i })).toBeVisible({ timeout: 10_000 });
  const forensikCb = await expectBoxAtLeast(page, '#forensik-nur-anomalien');
  console.log(`[MEASURE ${testInfo.project.name}] /audit forensikCb=${forensikCb.width}x${forensikCb.height}`);
  await page.screenshot({ path: shotPath(testInfo, 'audit'), fullPage: false });

  // /zeitmodelle
  await page.goto('/zeitmodelle', { waitUntil: 'domcontentloaded' });
  await page.getByRole('tab').nth(1).click();
  await page.getByRole('button', { name: 'Neues Zeitmodell' }).click();
  await page.getByLabel('Name').waitFor({ state: 'visible' });
  const zmActiveCb = await expectBoxAtLeast(page, 'label:has-text("Aktiv") input[type="checkbox"]');
  const zmDayCb = await expectBoxAtLeast(page, 'label:has-text("mo") input[type="checkbox"]');
  const zmSmall = await targetSizeVerstoesse(page, 'main', 24);
  console.log(`[MEASURE ${testInfo.project.name}] /zeitmodelle aktivCb=${zmActiveCb.width}x${zmActiveCb.height} dayCb=${zmDayCb.width}x${zmDayCb.height} small=${JSON.stringify(zmSmall)}`);
  await page.screenshot({ path: shotPath(testInfo, 'zeitmodelle'), fullPage: false });
  expect(zmSmall, '/zeitmodelle small targets').toEqual([]);
});

test('#294 Cockpit guide satisfies >=24px target size on Desktop & Mobile', async ({ page }, testInfo) => {
  await applyRequestedViewport(page, testInfo);
  await seedSession(page, ADMIN_USER);
  await installExtendedMock(page, ADMIN_USER);
  await page.goto('/cockpit', { waitUntil: 'domcontentloaded' });
  const cGuide = await expectBoxAtLeast(page, 'button:has-text("Wie funktioniert dieser Bereich?")');
  console.log(`[MEASURE ${testInfo.project.name}] /cockpit guide=${cGuide.width}x${cGuide.height}`);
});

test('#294 Employee pages satisfy >=24px target size on Desktop & Mobile', async ({ page }, testInfo) => {
  await applyRequestedViewport(page, testInfo);
  await seedSession(page, MA_USER);
  await installExtendedMock(page, MA_USER);

  for (const route of ['/time-tracking', '/dashboard', '/antraege', '/passwort']) {
    await page.goto(route, { waitUntil: 'domcontentloaded' });
    await expect(page.locator('h1').first()).toBeVisible({ timeout: 10_000 });
    const gBox = await expectBoxAtLeast(page, 'button:has-text("Wie funktioniert dieser Bereich?")');
    console.log(`[MEASURE ${testInfo.project.name}] ${route} guide=${gBox.width}x${gBox.height}`);
    if (route === '/passwort') {
      const pushCb = await expectBoxAtLeast(page, '[data-testid="push-alert-settings-card"] input[type="checkbox"]');
      console.log(`[MEASURE ${testInfo.project.name}] /passwort pushCb=${pushCb.width}x${pushCb.height}`);
      await page.screenshot({ path: shotPath(testInfo, 'passwort'), fullPage: true });
    }
  }
});
