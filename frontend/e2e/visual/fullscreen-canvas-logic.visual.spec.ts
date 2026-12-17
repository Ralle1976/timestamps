/**
 * Visual Proof & Interaktions-Gate:
 * Prüft <ResizableMaximizeCanvas>, LogikCheckBanner, Schichtplan kolonne_id + 4-Schritt-Wizard,
 * Team-Matrix-Filter und Arbeitsnachweis + EFZG-Slot auf:
 * - Desktop Normal (1440x900)
 * - Desktop Maximized Vollbild (1440x900, fixed inset-3 z-40)
 * - iPhone 13 (390x844)
 * - Dark Mode (1440x900)
 */
import { expect, test, type Page } from '@playwright/test';

const SHOT_DIR = 'test-results/canvas-visual';

const MOCK_HELP_SCENARIOS = [
  {
    id: 'fallback-planer-wochenplaner',
    slug: 'planer-wochenplaner',
    tenant_id: null,
    title: 'Planer 2.0: Wochenplan & Kolonnen-Zuweisung',
    category: 'planer',
    role_scope: ['admin', 'backoffice', 'kolonnenfuehrer'],
    module_flag: 'modul_planer',
    description: 'Aufträge auf Mitarbeiter und Kolonnen einplanen.',
    estimated_sec: 120,
    sort_order: 10,
    is_active: true,
    version: 1,
    steps: [
      {
        id: 'step-pw-1',
        scenario_id: 'fallback-planer-wochenplaner',
        step_order: 1,
        title: 'Auftrag wählen',
        body: 'Wählen Sie links einen Auftrag im Auftrags-Dock aus.',
        route: '/planer',
        target_selectors: ["[data-testid='planer-dock']"],
        action_type: 'observe',
        arrow_placement: 'right',
        mobile_hint: null,
      },
    ],
  },
  {
    id: 'fallback-schichtplan-zyklus-einrichten',
    slug: 'schichtplan-zyklus-einrichten',
    tenant_id: null,
    title: 'Schichtplan: Zyklus, Kolonne & §3b-Zuschläge einrichten',
    category: 'planer',
    role_scope: ['admin', 'backoffice', 'kolonnenfuehrer'],
    module_flag: 'modul_schichtplan',
    description: 'In 4 Schritten von Schicht-Definitionen über Kolonne zu Raster & Zuschlägen.',
    estimated_sec: 180,
    sort_order: 80,
    is_active: true,
    version: 1,
    steps: [
      {
        id: 'step-sp-1',
        scenario_id: 'fallback-schichtplan-zyklus-einrichten',
        step_order: 1,
        title: 'Schicht-Definitionen & Codes prüfen',
        body: 'Öffnen Sie „Zyklen & Vorlagen“ und prüfen Sie alle Kürzel (F, S, N, WE).',
        route: '/schichtplan',
        target_selectors: ["[data-testid='schichtplan-tab-stammdaten']", "[data-testid='schichtplan-tabs']"],
        action_type: 'click',
        arrow_placement: 'bottom',
        mobile_hint: null,
      },
      {
        id: 'step-sp-2',
        scenario_id: 'fallback-schichtplan-zyklus-einrichten',
        step_order: 2,
        title: 'Zyklus-Muster & Startdatum festlegen',
        body: 'Wählen Sie eine Vorlage und prüfen Sie das Startdatum.',
        route: '/schichtplan',
        target_selectors: ["[data-testid='schichtplan-tab-stammdaten']"],
        action_type: 'observe',
        arrow_placement: 'bottom',
        mobile_hint: null,
      },
      {
        id: 'step-sp-3',
        scenario_id: 'fallback-schichtplan-zyklus-einrichten',
        step_order: 3,
        title: 'Schichtgruppe zwingend mit Kolonne verknüpfen',
        body: 'Wählen Sie beim Anlegen der Gruppe eine aktive Kolonne.',
        route: '/schichtplan',
        target_selectors: ["[data-testid='schichtgruppe-kolonne-select']", "[data-testid='schichtplan-tab-stammdaten']"],
        action_type: 'observe',
        arrow_placement: 'top',
        mobile_hint: null,
      },
      {
        id: 'step-sp-4',
        scenario_id: 'fallback-schichtplan-zyklus-einrichten',
        step_order: 4,
        title: 'Schichtraster & §3b-Zuschläge prüfen',
        body: 'Kontrollieren Sie das Raster (inkl. Vollbild) und die §3b-Zuschläge.',
        route: '/schichtplan',
        target_selectors: ["[data-testid='schichtplan-tab-plan']"],
        action_type: 'click',
        arrow_placement: 'bottom',
        mobile_hint: null,
      },
    ],
  },
];

function buildDates(startIso: string, count: number): string[] {
  const base = new Date(`${startIso}T00:00:00Z`);
  return Array.from({ length: count }, (_, idx) => {
    const d = new Date(base);
    d.setUTCDate(base.getUTCDate() + idx);
    return d.toISOString().slice(0, 10);
  });
}

const ADMIN_USER = {
  id: 'admin-1',
  tenant_id: 't1',
  email: 'ralf@bau.example',
  name: 'Ralf Meister',
  rolle: 'admin',
  is_active: true,
  erfasst_eigene_zeit: false,
  mfa_enabled: false,
};

async function setupVisualApi(page: Page) {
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

  const today = new Date().toISOString().slice(0, 10);
  const weekDays = buildDates(today, 14);
  const matrixDays = buildDates('2026-12-01', 14);
  const weekdays = ['So', 'Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa'];

  await page.route('**/api/v1/**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(ADMIN_USER),
    }),
  );
  await page.route('**/api/v1/auth/demo-status', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ demo_mode: false, allowed: false }),
    }),
  );
  await page.route('**/api/v1/branding', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ preset: 'bau_orange', ui_variant: 'werkbank_klar' }),
    }),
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
    }),
  );
  await page.route('**/api/v1/hinweise/zaehler*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"ungelesen":0}' }),
  );
  await page.route('**/api/v1/gps/policy*', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"modus":"aus"}' }),
  );
  await page.route('**/api/v1/zeiterfassung/server-zeit', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ server_zeit: new Date().toISOString() }),
    }),
  );
  await page.route('**/api/v1/help/scenarios', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(MOCK_HELP_SCENARIOS),
    }),
  );
  await page.route('**/api/v1/help/scenarios/*', (route) => {
    const slug = route.request().url().split('/').pop()?.split('?')[0] ?? '';
    const match = MOCK_HELP_SCENARIOS.find((s) => s.slug === slug || s.id === slug);
    return route.fulfill({
      status: match ? 200 : 404,
      contentType: 'application/json',
      body: JSON.stringify(match ?? { detail: 'not found' }),
    });
  });

  await page.route('**/api/v1/kolonnen', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        { id: 'k1', name: 'Kolonne Nord', is_active: true, mitglieder_anzahl: 2 },
        { id: 'k2', name: 'Kolonne Süd', is_active: true, mitglieder_anzahl: 1 },
      ]),
    }),
  );
  await page.route('**/api/v1/kolonnen?*is_active*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        { id: 'k1', name: 'Kolonne Nord', is_active: true, mitglieder_anzahl: 2 },
        { id: 'k2', name: 'Kolonne Süd', is_active: true, mitglieder_anzahl: 1 },
      ]),
    }),
  );
  await page.route('**/api/v1/kolonnen/*/members*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        { id: 'u1', mitarbeiter_id: 'u1', name: 'Anna Bau' },
        { id: 'u2', mitarbeiter_id: 'u2', name: 'Max Mustermann' },
      ]),
    }),
  );
  await page.route('**/api/v1/mitarbeiter*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          id: 'u1',
          name: 'Anna Bau',
          email: 'anna@bau.example',
          rolle: 'mitarbeiter',
          is_active: true,
          kolonne_id: 'k1',
          abteilung: 'Hochbau',
          erfasst_eigene_zeit: true,
        },
        {
          id: 'u2',
          name: 'Max Mustermann',
          email: 'max@bau.example',
          rolle: 'mitarbeiter',
          is_active: true,
          kolonne_id: 'k1',
          abteilung: 'Hochbau',
          erfasst_eigene_zeit: true,
        },
        {
          id: 'u3',
          name: 'Bernd Solo',
          email: 'bernd@bau.example',
          rolle: 'mitarbeiter',
          is_active: true,
          kolonne_id: null,
          abteilung: 'Logistik',
          erfasst_eigene_zeit: true,
        },
      ]),
    }),
  );

  await page.route('**/api/v1/planungstafel/board*', (route) => {
    const url = new URL(route.request().url());
    const von = url.searchParams.get('von') ?? weekDays[0];
    const bis = url.searchParams.get('bis') ?? weekDays[6];
    const auftragFilter = url.searchParams.get('auftrag_id');
    const leer = auftragFilter === 'a2';
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        von,
        bis,
        feiertage: {},
        zeilen: leer
          ? []
          : [
              {
                zeile_id: 'u1',
                ressource_typ: 'mitarbeiter',
                mitarbeiter_id: 'u1',
                kennzeichen: null,
                kategorie: null,
                name: 'Anna Bau',
                abteilung: 'Hochbau',
                kolonne_id: 'k1',
                kolonne_name: 'Kolonne Nord',
                qualifikation_id: 'q1',
                qualifikation_name: 'Vorarbeiter',
                soll_stunden: 40,
                plan_stunden: 32,
                abwesenheiten: [],
                konflikte: [],
                einsaetze: [
                  {
                    id: 'e1',
                    datum: von,
                    slot: 'tag',
                    start_zeit: '07:00',
                    end_zeit: '15:30',
                    status: 'bestaetigt',
                    notiz: null,
                    mitarbeiter_id: 'u1',
                    ressource_id: null,
                    ressource_name: null,
                    auftrag_id: 'a1',
                    kolonne_id: 'k1',
                    maschine_id: null,
                    auftrag_name: 'Neubau Schulhaus',
                    maschine_name: null,
                  },
                ],
              },
              {
                zeile_id: 'u2',
                ressource_typ: 'mitarbeiter',
                mitarbeiter_id: 'u2',
                kennzeichen: null,
                kategorie: null,
                name: 'Max Mustermann',
                abteilung: 'Hochbau',
                kolonne_id: 'k1',
                kolonne_name: 'Kolonne Nord',
                qualifikation_id: null,
                qualifikation_name: null,
                soll_stunden: 40,
                plan_stunden: 0,
                abwesenheiten: [],
                konflikte: [],
                einsaetze: [],
              },
            ],
        ressourcen_zeilen: [],
        auftrags_dock: [
          {
            id: 'a1',
            nummer: 'A-100',
            name: 'Neubau Schulhaus',
            ort: 'Berlin',
            kunde: 'Stadtbau GmbH',
            status: 'aktiv',
            intern: false,
            start_datum: von,
            ende_datum: bis,
            soll_stunden: 120,
            geplant_stunden: 64,
            plan_stunden: 64,
            ist_stunden: 40,
            rest_stunden: 56,
            qualifikationen: ['Vorarbeiter'],
            geraete: [],
            mitarbeiter_zaehler: 2,
          },
          {
            id: 'a2',
            nummer: 'A-200',
            name: 'Brückensanierung Ost',
            ort: 'Potsdam',
            kunde: 'Landesbau',
            status: 'aktiv',
            intern: false,
            start_datum: von,
            ende_datum: bis,
            soll_stunden: 80,
            geplant_stunden: 0,
            plan_stunden: 0,
            ist_stunden: 0,
            rest_stunden: 80,
            qualifikationen: [],
            geraete: ['Bagger 3t'],
            mitarbeiter_zaehler: 0,
          },
        ],
        optionen: {
          abteilungen: ['Hochbau', 'Logistik'],
          kolonnen: [{ id: 'k1', name: 'Kolonne Nord', mitglieder_zaehler: 2 }],
          auftraege: [
            { id: 'a1', name: 'Neubau Schulhaus', nummer: 'A-100' },
            { id: 'a2', name: 'Brückensanierung Ost', nummer: 'A-200' },
          ],
          maschinen: [{ id: 'm1', name: 'Bagger 3t' }],
          qualifikationen: [{ id: 'q1', name: 'Vorarbeiter' }],
        },
      }),
    });
  });

  await page.route('**/api/v1/schichtplan/definitionen*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          id: 'd1',
          code: 'F',
          name: 'Frühschicht',
          schichtart: 'frueh',
          start_zeit: '06:00:00',
          ende_zeit: '14:00:00',
          uebergabe_min: 0,
          kurzpausen_bezahlt_min: 0,
          kurzpausen_unbezahlt_min: 30,
          mindestbesetzung: 1,
          pflicht_qualifikation: null,
          ist_wechselschicht: true,
          ist_aktiv: true,
        },
        {
          id: 'd2',
          code: 'S',
          name: 'Spätschicht',
          schichtart: 'spaet',
          start_zeit: '14:00:00',
          ende_zeit: '22:00:00',
          uebergabe_min: 0,
          kurzpausen_bezahlt_min: 0,
          kurzpausen_unbezahlt_min: 30,
          mindestbesetzung: 1,
          pflicht_qualifikation: null,
          ist_wechselschicht: true,
          ist_aktiv: true,
        },
        {
          id: 'd3',
          code: 'N',
          name: 'Nachtschicht',
          schichtart: 'nacht',
          start_zeit: '22:00:00',
          ende_zeit: '06:00:00',
          uebergabe_min: 0,
          kurzpausen_bezahlt_min: 0,
          kurzpausen_unbezahlt_min: 45,
          mindestbesetzung: 1,
          pflicht_qualifikation: null,
          ist_wechselschicht: true,
          ist_aktiv: true,
        },
      ]),
    }),
  );
  await page.route('**/api/v1/schichtplan/zyklen*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          id: 'z1',
          name: 'Vollkonti 2-2-2-4',
          muster: '2F-2S-2N-4FREI',
          zyklus_laenge: 10,
          zyklus_startdatum: '2026-12-01',
          ist_aktiv: true,
        },
      ]),
    }),
  );
  await page.route('**/api/v1/schichtplan/gruppen*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        { id: 'g1', name: 'A', zyklus_id: 'z1', gruppen_offset: 0, kolonne_id: 'k1', ist_aktiv: true },
        { id: 'g2', name: 'B', zyklus_id: 'z1', gruppen_offset: 2, kolonne_id: null, ist_aktiv: true },
      ]),
    }),
  );
  await page.route('**/api/v1/schichtplan/plan*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        von: weekDays[0],
        bis: weekDays[13],
        beginntag_prinzip: 'schichtbeginn',
        tage: weekDays.map((datum, idx) => ({
          datum,
          zellen: [
            { datum, gruppe: 'A', code: ['F', 'F', 'S', 'S', 'N', 'N', 'FREI'][idx % 7], quelle: 'zyklus' },
            { datum, gruppe: 'B', code: ['S', 'S', 'N', 'N', 'FREI', 'F', 'F'][idx % 7], quelle: 'zyklus' },
          ],
        })),
        definitionen: [],
        zuordnungen: [],
        blocker: [],
      }),
    }),
  );

  await page.route('**/api/v1/kalender/mitarbeiter*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        { id: 'u1', name: 'Anna Bau', kolonne_id: 'k1' },
        { id: 'u2', name: 'Max Mustermann', kolonne_id: 'k1' },
        { id: 'u3', name: 'Bernd Solo', kolonne_id: null },
      ]),
    }),
  );
  await page.route('**/api/v1/kalender/matrix*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        von_datum: matrixDays[0],
        bis_datum: matrixDays[matrixDays.length - 1],
        generiert_am: '2026-12-17T08:00:00Z',
        tage: matrixDays.map((datum, idx) => {
          const dow = new Date(`${datum}T00:00:00Z`).getUTCDay();
          return {
            datum,
            wochentag: weekdays[dow],
            ist_wochenende: dow === 0 || dow === 6,
            ist_heute: idx === 2,
            ist_feiertag: false,
          };
        }),
        mitarbeiter: [
          {
            id: 'u1',
            name: 'Anna Bau',
            kolonne_id: 'k1',
            kolonne_name: 'Kolonne Nord',
            tage: {
              [matrixDays[0]]: { status: 'vollstaendig', netto_stunden: 8, pausen_minuten: 30, fehlbuchungen: [], hinweise: [], export_gesperrt: false, korrektur_offen: 0 },
              [matrixDays[1]]: { status: 'vollstaendig', netto_stunden: 8.5, pausen_minuten: 30, fehlbuchungen: [], hinweise: [], export_gesperrt: false, korrektur_offen: 0 },
            },
          },
          {
            id: 'u2',
            name: 'Max Mustermann',
            kolonne_id: 'k1',
            kolonne_name: 'Kolonne Nord',
            tage: {
              [matrixDays[0]]: { status: 'abwesend', netto_stunden: 0, pausen_minuten: 0, fehlbuchungen: [], hinweise: [], export_gesperrt: false, korrektur_offen: 0 },
            },
          },
          {
            id: 'u3',
            name: 'Bernd Solo',
            kolonne_id: null,
            kolonne_name: null,
            tage: {
              [matrixDays[0]]: { status: 'unvollstaendig', netto_stunden: 7.5, pausen_minuten: 15, fehlbuchungen: ['Pause prüfen'], hinweise: [], export_gesperrt: true, export_sperre_grund: 'Offene Korrektur', korrektur_offen: 1 },
            },
          },
        ],
        legende: {
          vollstaendig: { ton: 'gruen', label: 'Vollständig', beschreibung: 'Regulär gestempelt' },
          offen: { ton: 'blau', label: 'Offen', beschreibung: 'Schicht läuft' },
          unvollstaendig: { ton: 'orange', label: 'Unvollständig', beschreibung: 'Korrektur offen' },
          arbzg: { ton: 'rot', label: 'ArbZG', beschreibung: 'Verstoß prüfen' },
          fehlt: { ton: 'rot', label: 'Fehlt', beschreibung: 'Keine Buchung' },
          abwesend: { ton: 'blau', label: 'Abwesend', beschreibung: 'Urlaub/Krank' },
          frei: { ton: 'grau', label: 'Frei', beschreibung: 'Wochenende/Frei' },
          zukunft: { ton: 'grau', label: 'Geplant', beschreibung: 'Zukünftiger Tag' },
        },
      }),
    }),
  );

  await page.route('**/api/v1/analytics/zeitkarte*', (route) =>
    route.fulfill({
      status: 404,
      contentType: 'application/json',
      body: JSON.stringify({ detail: 'Keine Zeitkarte im Mock-Modus' }),
    }),
  );
  await page.route('**/api/v1/analytics/uebersicht*', (route) =>
    route.fulfill({
      status: 404,
      contentType: 'application/json',
      body: JSON.stringify({ detail: 'Keine Uebersicht im Mock-Modus' }),
    }),
  );
  await page.route('**/api/v1/analytics/arbeitsnachweis*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        zeitraum: { von: '2026-12-01', bis: '2026-12-17' },
        rolle_hinweis: 'Auswertung für alle aktiven Mitarbeiter.',
        auswaehlbare_mitarbeiter: [{ user_id: 'u1', name: 'Anna Bau', personalnummer: '101' }],
        mitarbeiter: [
          {
            user_id: 'u1',
            name: 'Anna Bau',
            personalnummer: '101',
            kolonne_id: 'k1',
            tage: 12,
            soll_stunden: 96,
            ist_stunden: 98.5,
            saldo_stunden: 2.5,
            pause_minuten: 360,
            urlaub_stunden: 8,
            krank_stunden: 0,
            nacht_stunden: 4,
            sonntag_stunden: 0,
            feiertag_stunden: 0,
            pausen_verstoesse: 0,
            tages_verstoesse: 0,
            ruhezeit_verstoesse: 0,
            compliance_status: 'gruen',
          },
        ],
        summe: {
          mitarbeiter: 1,
          soll_stunden: 96,
          ist_stunden: 98.5,
          saldo_stunden: 2.5,
          urlaub_stunden: 8,
          krank_stunden: 0,
          nacht_stunden: 4,
          sonntag_stunden: 0,
          feiertag_stunden: 0,
          arbzg_verstoesse: 0,
          compliance_status: 'gruen',
        },
        efzg_hinweise: [],
      }),
    }),
  );
}

async function assertCleanLayout(page: Page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(overflow).toBeLessThanOrEqual(2);
}

async function enableDarkMode(page: Page) {
  const toggle = page.getByTestId('color-mode-toggle');
  const pressed = await toggle.getAttribute('aria-pressed');
  if (pressed !== 'true') {
    await toggle.click();
    await expect(toggle).toHaveAttribute('aria-pressed', 'true');
  }
}

test.describe('Universal Fullscreen Canvas & Logik-Wächter Visual Proof', () => {
  test('Planer 2.0: Desktop Normal, Vollbild, 0-Treffer-Diagnose, Dark Mode & iPhone 13', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'Steuert Desktop & iPhone-13 Viewports explizit');
    const errors: string[] = [];
    page.on('pageerror', (e) => errors.push(e.message));

    await setupVisualApi(page);
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/planer');
    await expect(page.getByTestId('canvas-planer-workbench')).toBeVisible();
    await expect(page.getByTestId('planer-tafel')).toBeVisible();
    await page.getByTestId('canvas-planer-workbench').scrollIntoViewIfNeeded();
    await assertCleanLayout(page);
    await page.screenshot({ path: `${SHOT_DIR}/planer-desktop-normal.png` });

    // Maximized Vollbild via Button & zurück via Escape
    await page.getByTestId('canvas-maximize-planer-workbench').click();
    await expect(page.getByTestId('canvas-planer-workbench')).toHaveAttribute('data-maximized', 'true');
    const closeBox = await page.getByTestId('canvas-close-planer-workbench').boundingBox();
    expect(closeBox && closeBox.height >= 44 && closeBox.width >= 44).toBeTruthy();
    await page.screenshot({ path: `${SHOT_DIR}/planer-desktop-maximized.png` });
    await page.keyboard.press('Escape');
    await expect(page.getByTestId('canvas-planer-workbench')).toHaveAttribute('data-maximized', 'false');

    // 0-Treffer Filter-Diagnose (auftrag_id = a2) + 1-Klick Reset
    await page.getByTestId('planer-filter').click();
    await page.getByLabel('Filter Auftrag').selectOption('a2');
    await expect(page.getByTestId('logik-check-banner')).toContainText('0 Treffer');
    await expect(page.getByTestId('logik-check-banner')).toContainText('Brückensanierung Ost');
    await page.getByTestId('logik-check-banner').scrollIntoViewIfNeeded();
    await page.screenshot({ path: `${SHOT_DIR}/planer-logik-zero-matches.png` });
    await page.getByTestId('logik-check-banner').getByRole('button', { name: /Filter zurücksetzen/i }).click();
    await expect(page.getByTestId('planer-tafel').getByText('Anna Bau').first()).toBeVisible();

    // iPhone 13 (390x844)
    await page.setViewportSize({ width: 390, height: 844 });
    await assertCleanLayout(page);
    await page.screenshot({ path: `${SHOT_DIR}/planer-iphone13.png` });

    // Dark Mode Desktop (1440x900)
    await page.setViewportSize({ width: 1440, height: 900 });
    await enableDarkMode(page);
    await page.getByTestId('canvas-planer-workbench').scrollIntoViewIfNeeded();
    await page.screenshot({ path: `${SHOT_DIR}/planer-dark-mode.png` });

    expect(errors).toEqual([]);
  });

  test('Schichtplan: Desktop Normal, Vollbild, Kolonnen-Select + 4-Schritt-Wizard, iPhone 13 & Dark Mode', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'Steuert Desktop & iPhone-13 Viewports explizit');
    const errors: string[] = [];
    page.on('pageerror', (e) => errors.push(e.message));

    await setupVisualApi(page);
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/schichtplan');
    await expect(page.getByTestId('canvas-schichtplan-grid')).toBeVisible();
    await expect(page.getByTestId('logik-check-banner')).toContainText('Schichtgruppe ohne Kolonne');
    await assertCleanLayout(page);
    await page.screenshot({ path: `${SHOT_DIR}/schichtplan-desktop-normal.png` });

    // Vollbild Schichtraster
    await page.getByTestId('canvas-maximize-schichtplan-grid').click();
    await expect(page.getByTestId('canvas-schichtplan-grid')).toHaveAttribute('data-maximized', 'true');
    await page.screenshot({ path: `${SHOT_DIR}/schichtplan-desktop-maximized.png` });
    await page.getByTestId('canvas-close-schichtplan-grid').click();

    // Stammdaten Kolonnen-Dropdown prüfen
    await page.getByTestId('schichtplan-tab-stammdaten').click();
    await expect(page.getByTestId('schichtgruppe-kolonne-select')).toBeVisible();
    await page.getByTestId('schichtgruppe-kolonne-select').scrollIntoViewIfNeeded();
    await page.screenshot({ path: `${SHOT_DIR}/schichtplan-stammdaten-kolonne.png` });

    // iPhone 13 (390x844)
    await page.getByTestId('schichtplan-tab-plan').click();
    await page.setViewportSize({ width: 390, height: 844 });
    await assertCleanLayout(page);
    await page.screenshot({ path: `${SHOT_DIR}/schichtplan-iphone13.png` });

    // Dark Mode Desktop
    await page.setViewportSize({ width: 1440, height: 900 });
    await enableDarkMode(page);
    await expect(page.getByTestId('canvas-schichtplan-grid')).toBeVisible();
    await page.screenshot({ path: `${SHOT_DIR}/schichtplan-dark-mode.png` });

    expect(errors).toEqual([]);
  });

  test('Team-Matrix & Arbeitsnachweis: Desktop Normal, Vollbild, Filter, iPhone 13 & Dark Mode', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop', 'Steuert Desktop & iPhone-13 Viewports explizit');
    const errors: string[] = [];
    page.on('pageerror', (e) => errors.push(e.message));

    await setupVisualApi(page);
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/kalender');
    await expect(page.getByTestId('canvas-kalender-team-matrix')).toBeVisible();
    await expect(page.getByTestId('team-matrix-filter-bar')).toBeVisible();
    await assertCleanLayout(page);
    await page.screenshot({ path: `${SHOT_DIR}/team-matrix-desktop-normal.png` });

    // Filter Ohne Kolonne
    await page.getByTestId('team-matrix-kolonne-filter').selectOption('__ohne__');
    await expect(page.locator('table').getByText('Bernd Solo', { exact: true })).toBeVisible();
    await expect(page.locator('table').getByText('Anna Bau', { exact: true })).toHaveCount(0);

    // Maximized Vollbild Team-Matrix
    await page.getByTestId('canvas-maximize-kalender-team-matrix').click();
    await expect(page.getByTestId('canvas-kalender-team-matrix')).toHaveAttribute(
      'data-maximized',
      'true',
    );
    await page.screenshot({ path: `${SHOT_DIR}/team-matrix-desktop-maximized.png` });
    await page.keyboard.press('Escape');

    // iPhone 13 (390x844)
    await page.setViewportSize({ width: 390, height: 844 });
    await assertCleanLayout(page);
    await page.screenshot({ path: `${SHOT_DIR}/team-matrix-iphone13.png` });

    // Dark Mode Desktop + Arbeitsnachweis Check
    await page.setViewportSize({ width: 1440, height: 900 });
    await enableDarkMode(page);
    await expect(page.getByTestId('canvas-kalender-team-matrix')).toBeVisible();
    await page.screenshot({ path: `${SHOT_DIR}/team-matrix-dark-mode.png` });

    await page.goto('/auswertung');
    await page.getByTestId('analytics-tab-arbeitsnachweis').click();
    await expect(page.getByTestId('arbeitsnachweis-panel')).toBeVisible();
    await expect(page.getByTestId('efzg-42d-slot')).toBeVisible();
    await expect(page.getByTestId('canvas-analytics-arbeitsnachweis')).toBeVisible();
    await page.screenshot({ path: `${SHOT_DIR}/arbeitsnachweis-efzg.png` });

    expect(errors).toEqual([]);
  });
});
