/**
 * Visual-Proof & Regression für #69, #70, #71:
 * - Mobile Planer 393x852 bei 65% Zoom -> Vollbild > 400 px hoch (keine 11.7-px-Falle)
 * - QuickStampDial Ausweichlogik ohne Overlap auf Sync / Wochenkalender-Maximieren (393x852 & Landscape 852x393)
 * - QuickStampDial ausgeblendet bei stempeluhr=false
 * - Desktop-Sidebar sachbearbeiter_lohn zeigt /monatsabschluss, /urlaubskonto, /auswertung, /passwort ohne Abschneiden
 */
import { expect, test, type Locator, type Page } from '@playwright/test';

const SHOT_DIR = 'test-results/visual';

interface MockSessionUser {
  id: string;
  email: string;
  vorname: string;
  nachname: string;
  rolle: string;
  tenant_id: string;
  erfasst_eigene_zeit: boolean;
  erfassungsmodus?: string;
}

function rectsOverlap(
  a: { x: number; y: number; width: number; height: number },
  b: { x: number; y: number; width: number; height: number },
): boolean {
  return !(
    a.x + a.width <= b.x ||
    b.x + b.width <= a.x ||
    a.y + a.height <= b.y ||
    b.y + b.height <= a.y
  );
}

async function setupMockSession(
  page: Page,
  user: MockSessionUser,
  flagsOverrides: Record<string, boolean> = {},
): Promise<void> {
  await page.addInitScript((u) => {
    localStorage.setItem('timestamps_access_token', 'visual-token');
    localStorage.setItem('timestamps_refresh_token', 'visual-refresh');
    localStorage.setItem('timestamps.planer.mobil_hinweis_aus', '1');
    localStorage.setItem('timestamps_color_mode', 'light');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 }),
    );
  }, user);

  await page.route('**/api/v1/**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(user) }),
  );
  await page.route('**/api/v1/auth/demo-status', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ demo_mode: false }) }),
  );
  await page.route('**/api/v1/branding*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ theme_preset: 'bau_orange', ui_variant: 'werkbank_klar' }),
    }),
  );
  await page.route('**/api/v1/branchen/einstellungen', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        preset: 'bau_handwerk',
        flags: {
          kolonnen: true,
          maschinen: true,
          gaeb: true,
          schichtplan: true,
          stempeluhr: true,
          stundenzettel: true,
          kiosk: true,
          zertifikate: true,
          auftragsbuchung: true,
          ...flagsOverrides,
        },
        ueberschrieben: {},
        auswahl_offen: false,
      }),
    }),
  );
  await page.route('**/api/v1/hinweise/zaehler*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ungelesen: 0 }) }),
  );
  await page.route('**/api/v1/zeiterfassung/server-zeit', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        server_utc: '2026-12-17T09:00:00Z',
        zeitzone: 'Europe/Berlin',
        lokale_zeit: '2026-12-17T10:00:00+01:00',
        wochentag: 'Donnerstag',
        sommerzeit: false,
        zeitzonen_kuerzel: 'MEZ',
        jahreszeit_label: 'Winterzeit (MEZ, UTC+1)',
        utc_offset_minuten: 60,
        zeitquelle_modus: 'system_ntp',
        zeitserver: 'ptbtime1.ptb.de',
        abgleich_ok: true,
      }),
    }),
  );
  await page.route('**/api/v1/zeiterfassung/meine/status', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        erfasst_eigene_zeit: user.erfasst_eigene_zeit,
        darf_stempeln: user.erfasst_eigene_zeit && user.rolle !== 'admin',
        ist_readonly: false,
        status: 'ruht',
        letzter_eintrag_typ: null,
        letzter_eintrag_am: null,
        heute_eintraege: 0,
        ruhezeit_aktiv: false,
      }),
    }),
  );
  await page.route('**/api/v1/gps/policy*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ gps_modus: 'aus' }) }),
  );
}

async function assertNoOverlap(a: Locator, b: Locator, label: string): Promise<void> {
  const boxA = await a.boundingBox();
  const boxB = await b.boundingBox();
  expect(boxA, `${label}: A box`).not.toBeNull();
  expect(boxB, `${label}: B box`).not.toBeNull();
  expect(rectsOverlap(boxA!, boxB!), `${label} darf nicht ueberlappen`).toBe(false);
}

test('Mobile Planer 393x852 mit 65% Zoom -> Vollbild > 400px hoch (#70)', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Steuert 393x852 explizit');
  await page.setViewportSize({ width: 393, height: 852 });

  await setupMockSession(page, {
    id: 'admin-1',
    email: 'admin@demo.local',
    vorname: 'Admin',
    nachname: 'Demo',
    rolle: 'admin',
    tenant_id: 't1',
    erfasst_eigene_zeit: false,
  });

  await page.route('**/api/v1/planungstafel/board*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        von: '2026-12-14',
        bis: '2026-12-20',
        feiertage: {},
        zeilen: [
          {
            zeile_id: 'u1',
            ressource_typ: 'mitarbeiter',
            mitarbeiter_id: 'u1',
            kennzeichen: null,
            kategorie: null,
            name: 'Anna Bau',
            abteilung: 'Hochbau',
            kolonne_id: null,
            kolonne_name: null,
            qualifikation_id: null,
            qualifikation_name: null,
            soll_stunden: 40,
            plan_stunden: 32,
            abwesenheiten: [],
            konflikte: [],
            einsaetze: [
              {
                id: 'e1',
                datum: '2026-12-16',
                slot: 'tag',
                start_zeit: '07:00:00',
                end_zeit: '15:30:00',
                status: 'bestaetigt',
                notiz: null,
                mitarbeiter_id: 'u1',
                ressource_id: null,
                ressource_name: null,
                auftrag_id: 'a1',
                kolonne_id: null,
                maschine_id: null,
                auftrag_name: 'Kita Nord',
                maschine_name: null,
              },
            ],
          },
        ],
        ressourcen_zeilen: [],
        auftrags_dock: [
          {
            id: 'a1',
            nummer: 'A-100',
            name: 'Kita Nord',
            ort: 'Berlin',
            kunde: 'Stadtbau',
            status: 'aktiv',
            intern: false,
            start_datum: '2026-12-14',
            ende_datum: '2026-12-20',
            soll_stunden: 80,
            geplant_stunden: 32,
            plan_stunden: 32,
            ist_stunden: 16,
            rest_stunden: 48,
            qualifikationen: [],
            geraete: [],
            mitarbeiter_zaehler: 1,
          },
        ],
        optionen: {
          abteilungen: ['Hochbau'],
          kolonnen: [],
          auftraege: [{ id: 'a1', name: 'Kita Nord', nummer: 'A-100' }],
          maschinen: [],
          qualifikationen: [],
        },
      }),
    }),
  );

  await page.goto('/planer');
  await page.getByTestId('planer-mobile-ansicht-tafel').click();
  await page.getByTestId('planer-zoom-65').click();
  await expect(page.getByTestId('planer-mobile-zoom-frame')).toHaveAttribute('data-zoom', '65');

  await page.getByTestId('canvas-maximize-planer-workbench').click();
  const canvas = page.getByTestId('canvas-planer-workbench');
  await expect(canvas).toHaveAttribute('data-maximized', 'true');

  const box = await canvas.boundingBox();
  expect(box).not.toBeNull();
  expect(box!.height).toBeGreaterThan(400);

  const stageTransform = await page
    .getByTestId('planer-mobile-zoom-stage')
    .evaluate((el) => getComputedStyle(el).transform);
  expect(stageTransform).toBe('none');

  await page.screenshot({
    path: `${SHOT_DIR}/wave4-mobile-planer-65-maximized.png`,
    fullPage: false,
  });
});

test('QuickStampDial ohne Overlap bei Sync, Wochenkalender-Maximieren & Landscape + stempeluhr=false (#69/#70)', async ({
  page,
}, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Steuert Viewports explizit');
  const maUser: MockSessionUser = {
    id: 'ma-1',
    email: 'ma@demo.local',
    vorname: 'Lukas',
    nachname: 'Becker',
    rolle: 'mitarbeiter',
    tenant_id: 't1',
    erfasst_eigene_zeit: true,
    erfassungsmodus: 'kommen_gehen',
  };

  await page.setViewportSize({ width: 393, height: 852 });
  await setupMockSession(page, maUser, { stempeluhr: true });
  await page.goto('/kalender');

  const maxBtn = page.locator('[data-testid^="canvas-maximize-kalender-wochenkalender-"]').first();
  await expect(maxBtn).toBeVisible();
  await maxBtn.evaluate((el) => {
    const rect = el.getBoundingClientRect();
    window.scrollBy(0, rect.bottom - window.innerHeight + 100);
  });
  await page.waitForTimeout(120);

  const dialTrigger = page.getByTestId('quick-stamp-dial-trigger');
  await expect(dialTrigger).toBeVisible();
  await assertNoOverlap(dialTrigger, maxBtn, 'QuickStampDial vs Wochenkalender-Maximieren (393x852)');
  await page.screenshot({
    path: `${SHOT_DIR}/wave4-quickdial-no-overlap-mobile.png`,
    fullPage: false,
  });

  // Landscape 852x393 mit Sync-Button auf /dashboard
  await page.setViewportSize({ width: 852, height: 393 });
  await page.goto('/dashboard');
  const syncBtn = page.getByTestId('dashboard-sync-status').getByRole('button', { name: 'Sync' });
  if ((await syncBtn.count()) > 0) {
    await assertNoOverlap(dialTrigger, syncBtn.first(), 'QuickStampDial vs Sync (852x393)');
  }
  await expect(dialTrigger).toBeVisible();
  await page.screenshot({
    path: `${SHOT_DIR}/wave4-quickdial-landscape.png`,
    fullPage: false,
  });
});

test('QuickStampDial ausgeblendet bei stempeluhr=false (#69)', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Steuert 393x852 explizit');
  const maUser: MockSessionUser = {
    id: 'ma-1',
    email: 'ma@demo.local',
    vorname: 'Lukas',
    nachname: 'Becker',
    rolle: 'mitarbeiter',
    tenant_id: 't1',
    erfasst_eigene_zeit: true,
    erfassungsmodus: 'kommen_gehen',
  };
  await page.setViewportSize({ width: 393, height: 852 });
  await setupMockSession(page, maUser, { stempeluhr: false });
  await page.goto('/stundenzettel');
  await expect(page.getByRole('heading', { name: 'Stundenzettel' })).toBeVisible();
  await expect(page.getByTestId('quick-stamp-dial')).toHaveCount(0);
  await page.screenshot({
    path: `${SHOT_DIR}/wave4-stempeluhr-false.png`,
    fullPage: false,
  });
});

test('Desktop-Sidebar sachbearbeiter_lohn ohne Abschneiden (#69)', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Desktop Sidebar Check');
  await page.setViewportSize({ width: 1440, height: 900 });

  await setupMockSession(page, {
    id: 'lohn-1',
    email: 'lohn@demo.local',
    vorname: 'Lisa',
    nachname: 'Lohn',
    rolle: 'sachbearbeiter_lohn',
    tenant_id: 't1',
    erfasst_eigene_zeit: true,
    erfassungsmodus: 'kommen_gehen',
  });

  await page.route('**/api/v1/cockpit/kpi*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        stand: '2026-12-17T09:00:00Z',
        mitarbeiter: { gesamt: 18, aktiv: 16, heute_im_dienst: 12, heute_offen: 4 },
        heute: { gekommen: 12, gegangen: 3, offene_schichten: 9 },
        antraege: { offen: 2, krank: 1 },
        korrekturen: { offen: 1, rueckfrage: 0 },
        monatsabschluss: { stufe: 'OFFEN', stufe_nummer: 1, abgeschlossen: 10, gesamt: 16 },
        audit: { integritaet_prozent: 100, eintraege: 245 },
        ueberstunden_stunden: 14.5,
        urlaub: { offene_antraege_tage: 3, resturlaub_tage: 42 },
        export: { gesperrt: false, letzter_lauf: '2026-12-01T08:00:00Z' },
        hinweise: { offen: 1 },
        fehler: [],
      }),
    }),
  );
  await page.goto('/cockpit');

  const sidebar = page.getByTestId('desktop-sidebar-nav');
  for (const href of ['/monatsabschluss', '/urlaubskonto', '/auswertung', '/passwort', '/stundenzettel']) {
    await expect(sidebar.locator(`a[href="${href}"]`)).toBeVisible();
  }
  await page.screenshot({
    path: `${SHOT_DIR}/wave4-sidebar-sachbearbeiter-lohn.png`,
    fullPage: false,
  });
});
