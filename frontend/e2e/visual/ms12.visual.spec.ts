/**
 * Visual-Proof fuer das MS-12-Paket: Abwesenheiten, Urlaubskonto,
 * Monatsabschluss. Muster wie e2e/visual/integrationen.visual.spec.ts:
 * Auth aus localStorage, alle API-Antworten per page.route gemockt.
 */
import { expect, test, type Page } from '@playwright/test';

const ADMIN = {
  id: '11111111-1111-1111-1111-111111111111',
  email: 'admin@demo.local',
  vorname: 'Admin',
  nachname: 'Demo',
  rolle: 'admin',
  tenant_id: '22222222-2222-2222-2222-222222222222',
};

const MA_USER = '33333333-3333-3333-3333-333333333333';

const KATALOG = [
  {
    id: 'a1', tenant_id: 't', code: 'urlaub', bezeichnung: 'Erholungsurlaub',
    kategorie: 'urlaub', genehmigung_noetig: true, aktiv: true,
    max_tage_jahr: 24, bezahlt: true, farbe: '#3b82f6',
    hinweis: 'Antrag vor Urlaubsantritt stellen; Resturlaub verfaellt am 31.03.',
  },
  {
    id: 'a2', tenant_id: 't', code: 'krank', bezeichnung: 'Krankheit',
    kategorie: 'krank', genehmigung_noetig: false, aktiv: true,
    max_tage_jahr: null, bezahlt: true, farbe: '#ef4444',
    hinweis: 'AU-Bescheinigung ab dem 4. Kalendertag.',
  },
  {
    id: 'a3', tenant_id: 't', code: 'sonderurlaub', bezeichnung: 'Sonderurlaub',
    kategorie: 'sonstiges', genehmigung_noetig: true, aktiv: true,
    max_tage_jahr: 3, bezahlt: true, farbe: '#10b981',
    hinweis: 'Familiare Anlaesse nach BUrlG §6 Abs. 2.',
  },
];

const FERIEN = [
  {
    id: 'f1', tenant_id: 't', von_datum: '2026-12-24', bis_datum: '2027-01-02',
    bezeichnung: 'Betriebsferien Weihnachten', jahr: 2026,
    created_at: '2026-12-01T08:00:00+00:00',
  },
];

const KONTO = {
  id: 'k1', tenant_id: 't', user_id: MA_USER, vertreter_id: null, jahr: 2026,
  jahresanspruch_tage: 30, uebertrag_tage: 5, eintrittsdatum: null,
  austrittsdatum: null, verfallen_am: '2027-03-31', verreichte_tage_snapshot: null,
  notiz: null,
};

const STAND = {
  jahr: 2026, jahresanspruch_tage: 30, anspruch_anteilig_tage: 30,
  uebertrag_tage: 5, uebertrag_verfallen: false, verfallen_am: '2027-03-31',
  verbraucht_tage: 12, verbleibend_tage: 23, gesamtkontingent_tage: 35,
};

const KONTEN = [{ konto: KONTO, stand: STAND }];

const MITARBEITER = [{ id: MA_USER, name: 'Max Mustermann', kolonne_id: null }];

const KOLLISIONEN = [
  {
    user_id: '44444444-4444-4444-4444-444444444444',
    name: 'Erika Beispiel',
    typ: 'urlaub',
    von_datum: '2027-01-04',
    bis_datum: '2027-01-08',
    ist_vertreter: true,
  },
];

const STATUS = {
  jahr: 2026,
  monate: Array.from({ length: 12 }, (_, i) => ({
    jahr: 2026,
    monat: i + 1,
    stufe: i === 10 ? 'keine' : 'lohn',
    festgeschrieben: i !== 10,
  })),
};

const UEBERSICHT = [
  {
    user_id: MA_USER,
    name: 'Max Mustermann',
    personalnummer: '101',
    stufe: 'mitarbeiter',
    periode_status: 'OPEN',
    ist_festgehalt: false,
    employment_type: 'hourly',
    arbzg_bestaetigt: false,
    r8_blocker_count: 2,
    r8_blocker_codes: ['offene_nachbearbeitung', 'offene_korrektur'],
  },
  {
    user_id: '44444444-4444-4444-4444-444444444444',
    name: 'Erika Beispiel',
    personalnummer: '102',
    stufe: 'keine',
    periode_status: 'OPEN',
    ist_festgehalt: false,
    employment_type: 'hourly',
    arbzg_bestaetigt: false,
    r8_blocker_count: 0,
    r8_blocker_codes: [],
  },
];

const PERIODE_COCKPIT = {
  jahr: 2026,
  monat: 11,
  zeilen: UEBERSICHT,
  retro_deltas: [],
  festgehalt_schutz_anzahl: 0,
};

const CHECKLISTE = {
  ok: false,
  arbzg_anzahl: 1,
  blocker: [
    {
      code: 'offene_schichten',
      text: 'Offene Schichten ohne Stempel',
      details: ['12.11.2026 (Fruehschicht)'],
    },
    {
      code: 'offene_antraege',
      text: 'Offene Antraege ohne Entscheidung',
      details: ['Sonderurlaub 21.12.-22.12.'],
    },
  ],
};

const API = '/api/v1';

async function mitMockApi(page: Page): Promise<void> {
  await page.addInitScript((admin) => {
    localStorage.setItem('timestamps_access_token', 'visual-token');
    localStorage.setItem('timestamps_refresh_token', 'visual-refresh');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: admin, isAuthenticated: true }, version: 0 })
    );
  }, ADMIN);

  // Catch-all FIRST (LIFO order)
  await page.route('**/api/v1/**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(ADMIN) })
  );
  await page.route('**/api/v1/auth/demo-status', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ demo_mode: false }) })
  );
  await page.route('**/api/v1/branding*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ theme_preset: 'bau_orange', ui_variant: 'werkbank_klar' }) })
  );
  await page.route('**/api/v1/branchen/einstellungen', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        preset: 'bau_handwerk',
        flags: { kolonnen: true, maschinen: true, gaeb: true, schichtplan: true, stempeluhr: true, stundenzettel: true, kiosk: true, zertifikate: true, auftragsbuchung: true },
        ueberschrieben: {},
        auswahl_offen: false,
      }),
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
    })
  );
  await page.route(`**${API}/urlaubskonten/matrix?*`, (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        von: '2026-12-14',
        bis: '2026-12-27',
        tage: [],
        kolonnen: [],
        betriebsferien: [],
        feiertage: [],
        kollisionen: [],
        zeilen: [],
      }),
    })
  );
  await page.route(`**${API}/monatsabschluesse/periode-cockpit?*`, (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(PERIODE_COCKPIT),
    })
  );
  await page.route(`**${API}/abwesenheiten?*`, (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ katalog: KATALOG, betriebsferien: FERIEN }),
    })
  );
  await page.route(`**${API}/urlaubskonten/me?*`, (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ konto: KONTO, stand: STAND }),
    })
  );
  await page.route(`**${API}/urlaubskonten/kollisionen?*`, (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(KOLLISIONEN),
    })
  );
  await page.route(`**${API}/urlaubskonten?*`, (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(KONTEN),
    })
  );
  await page.route(`**${API}/kalender/mitarbeiter`, (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(MITARBEITER),
    })
  );
  await page.route(`**${API}/monatsabschluesse/status?*`, (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(STATUS),
    })
  );
  await page.route(`**${API}/monatsabschluesse/uebersicht?*`, (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(UEBERSICHT),
    })
  );
  await page.route(`**${API}/monatsabschluesse/*/*/*/checkliste`, (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(CHECKLISTE),
    })
  );
}

test('Abwesenheiten: Katalog-Karten und Betriebsferien', async ({ page }) => {
  await mitMockApi(page);
  await page.goto('/abwesenheiten');

  await expect(page.getByRole('heading', { name: 'Abwesenheiten' })).toBeVisible();
  await expect(page.getByText('Erholungsurlaub').first()).toBeVisible();
  await expect(page.getByText('Betriebsferien Weihnachten')).toBeVisible();

  await page.screenshot({
    path: 'test-results/visual/ms12-abwesenheiten.png',
    fullPage: true,
  });
});

test('Urlaubskonto: Stand-Karten und Kollisionspruefung', async ({ page }) => {
  await mitMockApi(page);
  await page.goto('/urlaubskonto');

  await expect(page.getByRole('heading', { name: 'Urlaubskonto & Abwesenheitsplaner' })).toBeVisible();
  await expect(page.getByText('Verbleibend').first()).toBeVisible();
  await expect(page.locator('body')).not.toContainText('NaN');

  await page.getByLabel('Von').fill('2027-01-04');
  await page.getByLabel('Bis').fill('2027-01-08');
  await page.getByRole('button', { name: /Zeitraum prüfen/ }).click();
  await expect(page.getByText('Erika Beispiel')).toBeVisible();
  await expect(page.getByText('Ihr Vertreter', { exact: true })).toBeVisible();

  await page.screenshot({
    path: 'test-results/visual/ms12-urlaubskonto.png',
    fullPage: true,
  });
});

test('Monatsabschluss: Checkliste mit Blockern', async ({ page }, testInfo) => {
  await mitMockApi(page);
  await page.goto('/monatsabschluss');

  await expect(page.getByRole('heading', { name: /Monatsabschluss/ })).toBeVisible();
  const scope =
    testInfo.project.name === 'desktop'
      ? page.getByTestId('canvas-monatsabschluss-cockpit').locator('table')
      : page.getByTestId('d6-cockpit-mobil');
  await expect(scope.getByText('Max Mustermann')).toBeVisible();

  await scope.getByRole('button', { name: 'Checkliste' }).first().click();
  await expect(scope.getByText('Offene Schichten ohne Stempel')).toBeVisible();
  await expect(scope.getByText('ArbZG-Warnungen: 1')).toBeVisible();
  await expect(scope.getByRole('button', { name: 'Prüfen' }).first()).toBeDisabled();
  await scope.getByLabel('ArbZG-Hinweise geprüft').first().check();
  await expect(scope.getByRole('button', { name: 'Prüfen' }).first()).toBeEnabled();

  await page.screenshot({
    path: 'test-results/visual/ms12-monatsabschluss.png',
    fullPage: true,
  });
});
