/**
 * Visual-Proof fuer das Integrations-Modul (MS 5).
 *
 * Kein Backend noetig: Auth wird aus dem localStorage gesetzt und alle
 * API-Antworten werden per page.route gemockt. Der Screenshot zeigt den
 * Dry-Run-Pruefbericht des Lohn-Exports und die Import-Vorschau.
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

const PROFILE = [
  {
    code: 'DATEV_LODAS',
    name: 'DATEV LODAS (ASCII-Import)',
    format: 'DATEV_LODAS_ASCII',
    hersteller: 'DATEV',
    encoding: 'cp1252',
    endung: '.txt',
    beschreibung: 'Satzarten 100/200, Semikolon, Dezimalkomma - lokal validiert.',
    braucht_kopfdaten: true,
    spalten: [],
  },
  {
    code: 'DATEV_LUG',
    name: 'DATEV Lohn und Gehalt (Bewegungsdaten)',
    format: 'DATEV_LUG_ASCII',
    hersteller: 'DATEV',
    encoding: 'cp1252',
    endung: '.dat',
    beschreibung: 'Feste Satzlaenge 80 + generierte Standard.ini.',
    braucht_kopfdaten: true,
    spalten: [],
  },
  {
    code: 'LEXWARE',
    name: 'Lexware Lohn+Gehalt',
    format: 'CSV',
    hersteller: 'Lexware',
    encoding: 'cp1252',
    endung: '.csv',
    beschreibung: 'Semikolon, CP1252, Dezimalkomma.',
    braucht_kopfdaten: false,
    spalten: ['Personalnummer', 'Lohnart', 'Wert'],
  },
];

const VORSCHAU = {
  profil: 'DATEV_LODAS',
  format: 'DATEV_LODAS_ASCII',
  zeitraum: { typ: 'monat', label: '11/2026', von: '2026-11-01', bis: '2026-11-30' },
  modus: 'DELTA',
  lauf_typ: 'NACHBERECHNUNG',
  leer: false,
  datei_name: 'TimeStamps_DATEV_LODAS_2026-11-01_2026-11-30.txt',
  anzahl: { neu: 2, korrekturen: 2, stornos: 1, unveraendert: 7 },
  summe_wert: '-4.50',
  format_fehler: [],
  hinweise: [
    'Keine Aenderungen gegenueber der Festschreibung ist nicht der Fall — 2 Korrekturen.',
  ],
  positionen: [
    {
      personalnummer: '0042',
      name: 'Max Mustermann',
      lohnart: '1000',
      bezeichnung: 'Normalstunden',
      wert: '168.00',
      kostenstelle: 'KOST-BAU',
      korrektur_typ: 'NEU',
    },
    {
      personalnummer: '0042',
      name: 'Max Mustermann',
      lohnart: '1001',
      bezeichnung: 'Ueberstunden',
      wert: '-2.50',
      kostenstelle: 'KOST-BAU',
      korrektur_typ: 'KORREKTUR',
    },
    {
      personalnummer: '0077',
      name: 'Erika Beispiel',
      lohnart: '1010',
      bezeichnung: 'Nachtstunden',
      wert: '-2.00',
      kostenstelle: 'KOST-NACHT',
      korrektur_typ: 'STORNO',
    },
  ],
  mitarbeiter: 2,
};

const LAEUFE = [
  {
    id: '33333333-3333-3333-3333-333333333333',
    batch_nummer: 3,
    profil_code: 'DATEV_LODAS',
    format_code: 'DATEV_LODAS_ASCII',
    zeitraum_von: '2026-11-01',
    zeitraum_bis: '2026-11-30',
    lauf_typ: 'NACHBERECHNUNG',
    status: 'FESTGESCHRIEBEN',
    positionen_anzahl: 5,
    summe_wert: '-4.50',
    datei_name: 'TimeStamps_DATEV_LODAS_2026-11-01_2026-11-30.txt',
    pruefsumme_sha256: 'abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789',
    erstellt_am: '2026-12-08T10:15:00+00:00',
  },
  {
    id: '44444444-4444-4444-4444-444444444444',
    batch_nummer: 2,
    profil_code: 'LEXWARE',
    format_code: 'CSV',
    zeitraum_von: '2026-11-01',
    zeitraum_bis: '2026-11-30',
    lauf_typ: 'ERSTLAUF',
    status: 'FESTGESCHRIEBEN',
    positionen_anzahl: 9,
    summe_wert: '412.00',
    datei_name: 'TimeStamps_LEXWARE_2026-11-01_2026-11-30.csv',
    pruefsumme_sha256: '1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef',
    erstellt_am: '2026-12-07T09:00:00+00:00',
  },
];

const IMPORT_VORSCHAU = {
  api_version: 'v1',
  dateiname: 'auftraege.csv',
  zeilen: [
    {
      zeilennummer: 2,
      name: 'Baustelle Nord',
      nummer: 'P-1001',
      kunde: 'Musterbau GmbH',
      adresse: 'Musterstrasse 1',
      start_datum: '2026-11-01',
      ende_datum: '2026-11-30',
      status: 'aktiv',
      aktion: 'anlegen',
      hinweis: null,
      fehler: [],
    },
    {
      zeilennummer: 3,
      name: 'Baustelle Süd',
      nummer: 'P-1002',
      kunde: 'Beispiel AG',
      adresse: 'Hauptstrasse 5',
      start_datum: '2026-12-01',
      ende_datum: null,
      status: 'aktiv',
      aktion: 'aktualisieren',
      hinweis: 'Auftragsnummer existiert bereits',
      fehler: [],
    },
    {
      zeilennummer: 4,
      name: '',
      nummer: '',
      kunde: '',
      adresse: '',
      start_datum: null,
      ende_datum: null,
      status: 'erledigt',
      aktion: 'fehler',
      hinweis: null,
      fehler: ['Name fehlt', 'Auftragsnummer fehlt', 'Status ungueltig'],
    },
  ],
  anzahl: { zeilen: 3, anlegen: 1, aktualisieren: 1, fehler: 1 },
};

async function mitMockApi(page: Page): Promise<void> {
  await page.addInitScript((admin) => {
    localStorage.setItem('timestamps_access_token', 'visual-token');
    localStorage.setItem('timestamps_refresh_token', 'visual-refresh');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: admin, isAuthenticated: true }, version: 0 })
    );
  }, ADMIN);

  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(ADMIN) })
  );
  await page.route('**/api/v1/lohn-export/profile', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ profile: PROFILE, api_version: 'v1' }),
    })
  );
  await page.route('**/api/v1/lohn-export/vorschau', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(VORSCHAU),
    })
  );
  await page.route('**/api/v1/lohn-export/laeufe?*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(LAEUFE),
    })
  );
  await page.route('**/api/v1/lohn-export/laeufe', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(LAEUFE),
    })
  );
  await page.route('**/api/v1/integrations/orders/import/vorschau', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(IMPORT_VORSCHAU),
    })
  );
}

test('Integrationsseite zeigt Dry-Run-Bericht und Import-Vorschau', async ({ page }) => {
  await mitMockApi(page);
  await page.goto('/integrationen');

  await expect(page.getByRole('heading', { name: 'Integrationen' })).toBeVisible();

  await page.getByRole('button', { name: /Vorschau \(Dry-Run\)/ }).click();
  await expect(page.getByText('Prüfbericht 11/2026 · NACHBERECHNUNG')).toBeVisible();
  await expect(page.getByText('KOST-BAU').first()).toBeVisible();
  await expect(page.getByRole('button', { name: /Festschreiben/ })).toBeEnabled();

  await page.screenshot({ path: 'test-results/visual/integrationen-export.png', fullPage: true });

  await page.getByRole('tab', { name: 'Auftrags-Import' }).click();
  const datei = page.locator('input[type="file"]');
  await datei.setInputFiles({
    name: 'auftraege.csv',
    mimeType: 'text/csv',
    buffer: Buffer.from('Name;Auftragsnummer\nBaustelle Nord;P-1001\n'),
  });
  await page.getByRole('button', { name: /Vorschau \(Dry-Run\)/ }).click();
  await expect(page.getByText('Vorschau · auftraege.csv')).toBeVisible();
  await expect(
    page.getByRole('cell', { name: 'aktualisieren', exact: true })
  ).toBeVisible();

  await page.screenshot({ path: 'test-results/visual/integrationen-import.png', fullPage: true });
});
