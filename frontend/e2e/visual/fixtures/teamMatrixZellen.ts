/**
 * Mock-API und Helfer für den Zell-Details-Proof der Team-Matrix (#65).
 * Alle Antworten werden im Browser-Kontext beantwortet; kein Backend nötig.
 */
import { type Page } from '@playwright/test';

export const DETAILS = '[data-testid="team-matrix-zell-details"]';
export const SCROLLER =
  '[data-testid="canvas-kalender-team-matrix"] .overflow-x-auto';
export const TAGE = Array.from(
  { length: 14 },
  (_, idx) => `2026-12-${String(idx + 1).padStart(2, '0')}`,
);
const WOCHENTAGE = ['So', 'Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa'];

const ADMIN_USER = {
  id: 'admin-1',
  tenant_id: 't1',
  email: 'admin@bau.example',
  name: 'Admin Beispiel',
  rolle: 'admin',
  is_active: true,
  erfasst_eigene_zeit: false,
  mfa_enabled: false,
};

const MITARBEITER = [
  { id: 'u1', name: 'Anna Beispiel', kolonne_id: 'k1' },
  { id: 'u2', name: 'Max Beispiel', kolonne_id: 'k1' },
  { id: 'u3', name: 'Bernd Beispiel', kolonne_id: null },
];

const OHNE_BEFUND = {
  fehlbuchungen: [],
  hinweise: [],
  export_gesperrt: false,
  korrektur_offen: 0,
};

export const MATRIX = {
  von_datum: TAGE[0],
  bis_datum: TAGE[TAGE.length - 1],
  generiert_am: '2026-12-17T08:00:00Z',
  tage: TAGE.map((datum, idx) => {
    const dow = new Date(`${datum}T00:00:00Z`).getUTCDay();
    return {
      datum,
      wochentag: WOCHENTAGE[dow],
      ist_wochenende: dow === 0 || dow === 6,
      ist_heute: false,
      ist_feiertag: idx === 5,
      feiertag: idx === 5 ? '1. Advent' : null,
    };
  }),
  mitarbeiter: [
    {
      ...MITARBEITER[0],
      kolonne_name: 'Kolonne Nord',
      tage: {
        [TAGE[0]]: { status: 'vollstaendig', netto_stunden: 8, pausen_minuten: 30, ...OHNE_BEFUND },
        [TAGE[1]]: {
          status: 'unvollstaendig',
          netto_stunden: 6.5,
          pausen_minuten: 15,
          fehlbuchungen: ['Gehen-Stempel fehlt', 'Pause kürzer als gesetzlich'],
          hinweise: ['Ruhezeit zum Folgetag nur 10,5 h'],
          export_gesperrt: true,
          export_sperre_grund: 'Offener Korrekturantrag vom 02.12.',
          korrektur_offen: 1,
        },
      },
    },
    {
      ...MITARBEITER[1],
      kolonne_name: 'Kolonne Nord',
      tage: {
        [TAGE[0]]: {
          status: 'arbzg',
          netto_stunden: 10.75,
          pausen_minuten: 30,
          fehlbuchungen: [],
          hinweise: ['Tagesarbeitszeit über 10 h'],
          export_gesperrt: false,
          korrektur_offen: 0,
        },
      },
    },
    {
      ...MITARBEITER[2],
      kolonne_name: null,
      tage: {
        [TAGE[0]]: { status: 'vollstaendig', netto_stunden: 7.5, pausen_minuten: 30, ...OHNE_BEFUND },
        [TAGE[5]]: { status: 'frei', netto_stunden: 0, pausen_minuten: 0, ...OHNE_BEFUND },
      },
    },
  ],
  legende: {
    vollstaendig: { ton: 'gruen', label: 'Vollständig', beschreibung: 'Regulär gestempelt' },
    offen: { ton: 'blau', label: 'Offen', beschreibung: 'Schicht läuft' },
    unvollstaendig: { ton: 'orange', label: 'Unvollständig', beschreibung: 'Korrektur offen' },
    arbzg: { ton: 'rot', label: 'ArbZG-Verstoß', beschreibung: 'Arbeitszeitgrenze überschritten' },
    fehlt: { ton: 'rot', label: 'Fehlbuchung', beschreibung: 'Keine Buchung' },
    abwesend: { ton: 'blau', label: 'Abwesend', beschreibung: 'Urlaub/Krank' },
    frei: { ton: 'grau', label: 'Frei', beschreibung: 'Wochenende/Frei' },
    zukunft: { ton: 'grau', label: 'Zukunft', beschreibung: 'Zukünftiger Tag' },
  },
};

export async function setupTeamMatrixApi(page: Page) {
  await page.addInitScript((admin) => {
    localStorage.setItem('timestamps_access_token', 'visual-token');
    localStorage.setItem('timestamps_refresh_token', 'visual-refresh');
    localStorage.setItem('timestamps.planer.mobil_hinweis_aus', '1');
    localStorage.setItem('timestamps_color_mode', 'light');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: admin, isAuthenticated: true }, version: 0 }),
    );
    localStorage.setItem(
      'timestamps.demoTour.v1.seen',
      JSON.stringify({ seen: true, version: 1 }),
    );
  }, ADMIN_USER);

  const json = (body: unknown, status = 200) => ({
    status,
    contentType: 'application/json',
    body: JSON.stringify(body),
  });

  await page.route('**/api/v1/**', (route) => route.fulfill(json([])));
  await page.route('**/api/v1/auth/me', (route) => route.fulfill(json(ADMIN_USER)));
  await page.route('**/api/v1/auth/demo-status', (route) =>
    route.fulfill(json({ demo_mode: false, allowed: false })),
  );
  await page.route('**/api/v1/branding', (route) =>
    route.fulfill(json({ preset: 'bau_orange', ui_variant: 'werkbank_klar' })),
  );
  await page.route('**/api/v1/branchen/einstellungen', (route) =>
    route.fulfill(
      json({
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
    ),
  );
  await page.route('**/api/v1/hinweise/zaehler*', (route) =>
    route.fulfill(json({ ungelesen: 0 })),
  );
  await page.route('**/api/v1/gps/policy*', (route) => route.fulfill(json({ modus: 'aus' })));
  await page.route('**/api/v1/zeiterfassung/server-zeit', (route) =>
    route.fulfill(json({ server_zeit: new Date().toISOString() })),
  );
  await page.route('**/api/v1/help/scenarios/*', (route) =>
    route.fulfill(json({ detail: 'not found' }, 404)),
  );
  await page.route('**/api/v1/kolonnen*', (route) =>
    route.fulfill(
      json([{ id: 'k1', name: 'Kolonne Nord', is_active: true, mitglieder_anzahl: 2 }]),
    ),
  );
  await page.route('**/api/v1/mitarbeiter*', (route) => route.fulfill(json(MITARBEITER)));
  await page.route('**/api/v1/kalender/mitarbeiter*', (route) =>
    route.fulfill(json(MITARBEITER)),
  );
  await page.route('**/api/v1/kalender/matrix*', (route) => route.fulfill(json(MATRIX)));
}

export const zelle = (page: Page, id: string, datum: string) =>
  page.getByTestId(`team-matrix-zelle-${id}-${datum}`);
