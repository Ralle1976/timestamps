/**
 * Visual-Proof & E2E-Browsertest fuer Pillar 4 (DB-Szenario-Wizards mit
 * Spotlight + animiertem SVG-Pfeil + Cross-Route-Navigation) und Mobile Planer
 * Zoom (65%/80%/100% + Kompakt-Fokus).
 */
import { expect, test, type Page } from '@playwright/test';

const ADMIN = {
  id: '11111111-1111-1111-1111-111111111111',
  email: 'admin@demo.local',
  vorname: 'Sabine',
  nachname: 'Mustermann',
  rolle: 'admin',
  tenant_id: '22222222-2222-2222-2222-222222222222',
  is_active: true,
  erfasst_eigene_zeit: false,
};

const SCENARIOS = [
  {
    id: 'sc-wochenplaner',
    slug: 'planer-wochenplaner',
    tenant_id: null,
    title: 'Planer 2.0: Wochenplaner & Auftragszuweisung',
    category: 'planer',
    role_scope: ['admin', 'disponent', 'projektleiter', 'kolonnenführer'],
    module_flag: null,
    description: 'Zeithorizont wählen, Aufträge zuweisen und Live-Konflikte prüfen.',
    estimated_sec: 120,
    sort_order: 10,
    is_active: true,
    version: 1,
    step_count: 2,
    steps: [
      {
        id: 'st-1',
        scenario_id: 'sc-wochenplaner',
        step_order: 1,
        title: 'Zeithorizont wählen',
        body: 'Schalten Sie zwischen Woche, 2 Wochen, Monat und Quartal um.',
        route: '/planer',
        target_selectors: ["[data-testid='planer-horizont-woche']"],
        action_type: 'click',
        action_payload: null,
        arrow_placement: 'bottom',
        mobile_hint: 'Nutzen Sie darunter die Zoom-Leiste (65% / 80% / 100%) und Kompakt-Fokus.',
      },
      {
        id: 'st-2',
        scenario_id: 'sc-wochenplaner',
        step_order: 2,
        title: 'Ressourcen-Stammdaten prüfen',
        body: 'Cross-Route-Sprung direkt in die Ressourcenverwaltung.',
        route: '/planer/ressourcen',
        target_selectors: ['main h1', 'main'],
        action_type: 'navigate',
        action_payload: null,
        arrow_placement: 'bottom',
        mobile_hint: 'Alle Qualifikationen bleiben hier mobil scrollbar.',
      },
    ],
  },
];

const MOCK_BOARD = {
  von: '2026-12-14',
  bis: '2026-12-20',
  feiertage: {},
  zeilen: [
    {
      zeile_id: 'ma-1',
      ressource_typ: 'mitarbeiter',
      mitarbeiter_id: 'ma-1',
      kennzeichen: null,
      kategorie: null,
      soll_stunden: 40,
      plan_stunden: 36,
      name: 'Max Mustermann',
      abteilung: 'Montage',
      kolonne_id: null,
      kolonne_name: null,
      qualifikation_id: null,
      qualifikation_name: null,
      abwesenheiten: [],
      einsaetze: [
        {
          id: 'ein-1',
          datum: '2026-12-16',
          slot: 'tag',
          start_zeit: '07:00:00',
          end_zeit: '16:00:00',
          status: 'bestaetigt',
          notiz: null,
          mitarbeiter_id: 'ma-1',
          ressource_id: null,
          ressource_name: null,
          auftrag_id: 'auf-1',
          kolonne_id: null,
          maschine_id: null,
          auftrag_name: 'Kita Sonnenblume',
          maschine_name: null,
        },
      ],
      konflikte: [],
    },
  ],
  ressourcen_zeilen: [],
  auftrags_dock: [
    {
      id: 'auf-1',
      nummer: 'A-2026-01',
      name: 'Kita Sonnenblume',
      kunde: 'Stadtbau',
      ort: 'Musterstadt',
      status: 'aktiv',
      intern: false,
      start_datum: '2026-12-14',
      ende_datum: '2026-12-20',
      soll_stunden: 80,
      ist_stunden: 24,
      plan_stunden: 24,
      rest_stunden: 56,
      qualifikationen: [],
      geraete: [],
      mitarbeiter_zaehler: 1,
    },
  ],
  optionen: {
    abteilungen: ['Montage'],
    kolonnen: [],
    auftraege: [{ id: 'auf-1', name: 'Kita Sonnenblume', nummer: 'A-2026-01' }],
    maschinen: [],
    qualifikationen: [],
  },
};

async function setupMockApi(page: Page) {
  await page.addInitScript((admin) => {
    localStorage.setItem('timestamps_access_token', 'visual-token');
    localStorage.setItem('timestamps_refresh_token', 'visual-refresh');
    localStorage.setItem('timestamps.planer.mobil_hinweis_aus', '1');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: admin, isAuthenticated: true }, version: 0 })
    );
  }, ADMIN);

  // Fallback fuer Hintergrund-API-Calls (spaetere spezifische Routen ueberschreiben diese Regel)
  await page.route('**/api/v1/**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({}) })
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(ADMIN) })
  );
  await page.route('**/api/v1/auth/demo-status', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ demo_mode: false }),
    })
  );
  await page.route('**/api/v1/branding', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ preset: 'bau_orange', ui_variant: 'werkbank_klar' }),
    })
  );
  await page.route('**/api/v1/branchen/einstellungen', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        preset: 'bau_handwerk',
        preset_name: 'Bau & Handwerk',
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
        },
        ueberschrieben: {},
        auswahl_offen: false,
        preset_gewaehlt_am: '2026-12-01T00:00:00Z',
      }),
    })
  );
  await page.route('**/api/v1/hinweise/zaehler*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ offen: 0, anzahl: 0 }) })
  );
  await page.route('**/api/v1/hinweise*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
  await page.route('**/api/v1/notifications/live-alerts*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
  await page.route('**/api/v1/gps/policy*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ gps_modus: 'optional' }) })
  );
  await page.route('**/api/v1/zeiterfassung/server-zeit', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        utc_iso: '2026-12-16T10:00:00Z',
        berlin_iso: '2026-12-16T11:00:00+01:00',
        quelle: 'system_ntp',
      }),
    })
  );
  await page.route('**/api/v1/zeiterfassung/history*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
  await page.route('**/api/v1/help/scenarios', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(
        SCENARIOS.map((sc) => ({
          id: sc.id,
          slug: sc.slug,
          tenant_id: sc.tenant_id,
          title: sc.title,
          category: sc.category,
          role_scope: sc.role_scope,
          module_flag: sc.module_flag,
          description: sc.description,
          estimated_sec: sc.estimated_sec,
          sort_order: sc.sort_order,
          is_active: sc.is_active,
          version: sc.version,
          step_count: sc.step_count,
        }))
      ),
    })
  );
  await page.route('**/api/v1/help/scenarios/*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(SCENARIOS[0]),
    })
  );
  await page.route('**/api/v1/planungstafel/board*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(MOCK_BOARD),
    })
  );
  await page.route('**/api/v1/planungstafel/ansichten*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
  await page.route('**/api/v1/planung/ressourcen*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
  await page.route('**/api/v1/planung/qualifikationen*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  );
}

test('Pillar 4 Wizard: Spotlight, animierter SVG-Pfeil und Cross-Route-Navigation', async ({
  page,
}, testInfo) => {
  const pageErrors: string[] = [];
  page.on('pageerror', (err) => pageErrors.push(err.message));

  await setupMockApi(page);
  await page.goto('/hilfe?wizard=planer-wochenplaner');

  await expect(page).toHaveURL(/\/planer$/);
  await expect(page.getByTestId('help-wizard-overlay')).toBeVisible();
  await expect(page.getByTestId('help-wizard-spotlight')).toBeVisible();
  await expect(page.getByTestId('help-wizard-arrow-svg')).toBeVisible();
  await expect(page.locator('#wizard-arrow')).toHaveCount(1);
  const pathD = await page.getByTestId('help-wizard-arrow-path').getAttribute('d');
  expect(pathD).toMatch(/^M \d+(?:\.\d+)? \d+(?:\.\d+)? Q/);

  if (testInfo.project.name === 'mobil') {
    await expect(page.getByTestId('help-wizard-mobile-hint')).toBeVisible();
  }

  await page.screenshot({
    path: `test-results/visual/pillar4-wizard-${testInfo.project.name}.png`,
    fullPage: false,
  });

  // Schritt 2 navigiert automatisch weiter auf /planer/ressourcen
  await page.getByTestId('help-wizard-next-btn').click();
  await expect(page).toHaveURL(/\/planer\/ressourcen$/);
  await expect(page.getByTestId('help-wizard-card')).toContainText('Ressourcen-Stammdaten prüfen');
  expect(pageErrors).toEqual([]);
});

test('Mobile Planer: Zoom 65% / 80% / 100% und Kompakt-Fokus', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobil', 'Mobile-Planer-Zoom ist für schmale Viewports (< 768 px)');
  const pageErrors: string[] = [];
  page.on('pageerror', (err) => pageErrors.push(err.message));

  await setupMockApi(page);
  await page.goto('/planer');

  await page.getByTestId('planer-mobile-ansicht-tafel').click();
  await expect(page.getByTestId('planer-mobile-zoom-bar')).toBeVisible();
  await expect(page.getByTestId('planer-mobile-zoom-frame')).toHaveAttribute('data-zoom', '100');

  await page.getByTestId('planer-zoom-65').click();
  await expect(page.getByTestId('planer-mobile-zoom-frame')).toHaveAttribute('data-zoom', '65');
  await expect(page.getByTestId('planer-zoom-pan-hint')).toBeVisible();

  await page.getByTestId('planer-kompakt-fokus-toggle').click();
  await expect(page.getByTestId('planer-mobile-zoom-frame')).toHaveAttribute('data-compact-focus', 'true');
  await expect(page.getByTestId('planer-kompakt-fokus-toggle')).toContainText('Fokus beenden');

  await page.screenshot({
    path: 'test-results/visual/pillar4-mobile-planer-zoom-fokus.png',
    fullPage: false,
  });
  expect(pageErrors).toEqual([]);
});
