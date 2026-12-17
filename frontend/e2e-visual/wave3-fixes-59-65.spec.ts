/**
 * Visual-Proof Wave 3 Frontend Fixes (#59–#65 & #56):
 * - #59 PresetOnboardingDialog: 393x727 Portrait, 727x393 Landscape, 1440x900 Desktop
 * - #60 & #65 TeamMatrix (/kalender): kein horizontaler Viewport-Overflow + Zell-Tap Detail-Leiste
 * - #61 DashboardPage (/dashboard): Erfassungsmodus-Hinweis 1x + Leitfaden beschreibt nur sichtbare Controls
 * - #63 MonatsabschlussPage (/monatsabschluss): Per-Zeile ArbZG-Check vor "Prüfen"
 * - #64 AnalyticsPage (/auswertung): data-testid="analytics-tab-uebersicht" + keine internen Architekturtexte
 * - #56 UrlaubskontoPage (/urlaubskonto): 500-Fehler zeigt Fehlermeldung statt stillem Empty-State
 */
import { test, expect, type Page, type Locator } from '@playwright/test';
import path from 'node:path';

const AUSGABE = path.join(process.cwd(), 'visual-proof');
const TENANT = '11111111-1111-1111-1111-111111111111';
const ADMIN_ID = '12345678-1234-1234-1234-123456789013';
const MA_A_ID = '22345678-1234-1234-1234-123456789014';
const MA_B_ID = '32345678-1234-1234-1234-123456789015';

const ADMIN_USER = {
  id: ADMIN_ID,
  email: 'admin@demo.local',
  vorname: 'Rita',
  nachname: 'Sachbearbeitung',
  rolle: 'admin',
  tenant_id: TENANT,
  erfasst_eigene_zeit: false,
};

const MA_USER = {
  id: MA_A_ID,
  email: 'lukas@demo.local',
  vorname: 'Lukas',
  nachname: 'Becker',
  rolle: 'mitarbeiter',
  erfassungsmodus: 'kommen_gehen',
  kolonne_id: 'kol-1',
  kolonnen: [{ id: 'kol-1', name: 'Kolonne Nord' }],
  tenant_id: TENANT,
  erfasst_eigene_zeit: true,
};

const PRESET_KATALOG = {
  module: [
    { id: 'kolonnen', label: 'Kolonnen', beschreibung: 'Teams verwalten' },
    { id: 'maschinen', label: 'Maschinen', beschreibung: 'Maschineneinsatz' },
    { id: 'gaeb', label: 'GAEB', beschreibung: 'Leistungsverzeichnis' },
    { id: 'schichtplan', label: 'Schichtplan', beschreibung: 'Schichten planen' },
    { id: 'stempeluhr', label: 'Stempeluhr', beschreibung: 'Live stempeln' },
    { id: 'stundenzettel', label: 'Stundenzettel', beschreibung: 'Wochenbogen' },
    { id: 'kiosk', label: 'Kiosk', beschreibung: 'Terminal' },
    { id: 'zertifikate', label: 'Zertifikate', beschreibung: 'Nachweise' },
    { id: 'auftragsbuchung', label: 'Auftragsbuchung', beschreibung: 'Auftragszeiten' },
  ],
  presets: [
    {
      id: 'bau_handwerk',
      name: 'Bau & Handwerk',
      beschreibung: 'Kolonnen, Maschinen, GAEB und Schichtplan für Baustellen und Handwerk.',
      flags: { kolonnen: true, maschinen: true, gaeb: true, schichtplan: true, stempeluhr: true, auftragsbuchung: true },
    },
    {
      id: 'buero_agentur',
      name: 'Büro & Agentur',
      beschreibung: 'Stundenzettel und Auftragsbuchung für Büro- und Projektteams.',
      flags: { stundenzettel: true, auftragsbuchung: true },
    },
    {
      id: 'einzelbetrieb',
      name: 'Einzelbetrieb',
      beschreibung: 'Kompakte Zeiterfassung ohne Kolonnen oder Schichtplan.',
      flags: { stempeluhr: true, stundenzettel: true, auftragsbuchung: true },
    },
    {
      id: 'industrie_schicht',
      name: 'Industrie & Schichtbetrieb',
      beschreibung: 'Schichtplan und Kiosk-Terminal für Mehrschichtbetriebe.',
      flags: { schichtplan: true, stempeluhr: true, kiosk: true },
    },
    {
      id: 'gastro_pflege',
      name: 'Gastro & Pflege',
      beschreibung: 'Schichtplan und Kiosk-Terminal für Dienstleistungsbetriebe.',
      flags: { schichtplan: true, stempeluhr: true, kiosk: true },
    },
  ],
};

function baue21TageMatrix() {
  const tage = Array.from({ length: 21 }, (_, idx) => {
    const tagNr = String(idx + 1).padStart(2, '0');
    const datum = `2026-12-${tagNr}`;
    const wt = ['Di', 'Mi', 'Do', 'Fr', 'Sa', 'So', 'Mo'][idx % 7];
    const we = wt === 'Sa' || wt === 'So';
    return {
      datum,
      wochentag: wt,
      ist_wochenende: we,
      ist_feiertag: false,
      feiertag: null,
      ist_heute: idx === 16,
    };
  });

  const makeCells = (specialDay: string) => {
    const out: Record<string, unknown> = {};
    for (const t of tage) {
      if (t.datum === specialDay) {
        out[t.datum] = {
          status: 'arbzg',
          netto_stunden: 10.5,
          pausen_minuten: 30,
          fehlbuchungen: ['Pause um 15 Min. unterschritten (ArbZG §4)'],
          hinweise: ['Tageshöchstarbeitszeit >10 Std. prüfen'],
          export_gesperrt: true,
          export_sperre_grund: 'Offener Korrekturantrag #K-402',
          korrektur_offen: 1,
        };
      } else {
        out[t.datum] = {
          status: t.ist_wochenende ? 'frei' : 'vollstaendig',
          netto_stunden: t.ist_wochenende ? 0 : 8,
          pausen_minuten: t.ist_wochenende ? 0 : 30,
          fehlbuchungen: [],
          hinweise: [],
          export_gesperrt: false,
          export_sperre_grund: null,
          korrektur_offen: 0,
        };
      }
    }
    return out;
  };

  return {
    von_datum: '2026-12-01',
    bis_datum: '2026-12-21',
    tage,
    mitarbeiter: [
      {
        id: MA_A_ID,
        name: 'Lukas Becker',
        kolonne_id: 'kol-1',
        kolonne_name: 'Kolonne Nord',
        tage: makeCells('2026-12-03'),
      },
      {
        id: MA_B_ID,
        name: 'Anna Monteurin',
        kolonne_id: 'kol-2',
        kolonne_name: 'Kolonne Süd',
        tage: makeCells('2026-12-08'),
      },
    ],
    legende: {
      vollstaendig: { label: 'Vollständig', ton: 'gruen', beschreibung: 'Schicht vollständig erfasst' },
      offen: { label: 'Offen', ton: 'blau', beschreibung: 'Schicht läuft noch' },
      unvollstaendig: { label: 'Unvollständig', ton: 'orange', beschreibung: 'Buchung unvollständig' },
      arbzg: { label: 'ArbZG-Verstoß', ton: 'rot', beschreibung: 'ArbZG-Hinweis liegt vor' },
      fehlt: { label: 'Fehlt', ton: 'rot', beschreibung: 'Keine Buchung vorhanden' },
      abwesend: { label: 'Abwesend', ton: 'violett', beschreibung: 'Urlaub oder Krankheit' },
      frei: { label: 'Frei', ton: 'grau', beschreibung: 'Kein Arbeitstag' },
      zukunft: { label: 'Zukunft', ton: 'grau', beschreibung: 'Liegt in der Zukunft' },
    },
    generiert_am: '2026-12-17T08:00:00Z',
  };
}

async function einloggen(page: Page, user: Record<string, unknown>): Promise<void> {
  await page.addInitScript((u) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 }),
    );
  }, user);
}

async function stubApi(
  page: Page,
  opts: {
    user?: Record<string, unknown>;
    auswahlOffen?: boolean;
    urlaubsFehler500?: boolean;
  } = {},
): Promise<void> {
  const user = opts.user ?? ADMIN_USER;
  const auswahlOffen = opts.auswahlOffen ?? false;
  const matrix = baue21TageMatrix();

  await page.route('**/api/v1/**', async (route) => {
    const pfad = new URL(route.request().url()).pathname.replace('/api/v1', '');
    const json = (data: unknown, status = 200) =>
      route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(data) });

    if (pfad === '/auth/demo-status') {
      return json({ demo_mode: false, sandbox_active: false });
    }
    if (pfad === '/auth/me') return json(user);
    if (pfad === '/branding') {
      return json({ theme_preset: 'bau_orange', ui_variant: 'werkbank_klar' });
    }
    if (pfad === '/branchen/einstellungen') {
      return json({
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
        auswahl_offen: auswahlOffen,
        preset_gewaehlt_am: auswahlOffen ? null : '2026-12-01T09:00:00+01:00',
      });
    }
    if (pfad === '/branchen/presets') return json(PRESET_KATALOG);
    if (pfad === '/hinweise/zaehler') return json({ warnung: 0, kritisch: 0 });
    if (pfad === '/hinweise') return json({ hinweise: [], zaehler: { warnung: 0, kritisch: 0 } });
    if (pfad === '/notifications/live-alerts') return json({ worked_today_min: 0, alerts: [] });
    if (pfad === '/audit-history') return json({ total: 0, items: [] });
    if (pfad === '/settings/arbzg') return json({ arbzg_zeitzone: 'Europe/Berlin' });
    if (pfad === '/settings/clock-drift') {
      return json({ clock_drift_warn_sec: 120, clock_drift_block_sec: 600 });
    }
    if (pfad === '/zeiterfassung/meine/status' || pfad === '/time-entries/status') {
      return json({
        erfasst_eigene_zeit: true,
        darf_stempeln: true,
        ist_readonly: false,
        status: 'ruht',
        letzter_eintrag_typ: null,
        letzter_eintrag_am: null,
        heute_eintraege: 0,
      });
    }
    if (pfad === '/zeiterfassung/history' || pfad === '/time-entries' || pfad === '/time-entries/today') {
      return json([]);
    }
    if (pfad === '/zeiterfassung/server-zeit') {
      return json({
        server_utc: new Date().toISOString(),
        zeitzone: 'Europe/Berlin',
        lokale_zeit: '09:00',
        wochentag: 'Do',
        sommerzeit: false,
        zeitzonen_kuerzel: 'MEZ',
        jahreszeit_label: 'Winterzeit',
        utc_offset_minuten: 60,
        zeitquelle_modus: 'system_ntp',
        zeitserver: 'pool.ntp.org',
      });
    }
    if (pfad === '/kolonnen' || pfad === '/teams') {
      return json([
        { id: 'kol-1', name: 'Kolonne Nord', is_active: true, created_at: '2026-01-01T00:00:00Z' },
        { id: 'kol-2', name: 'Kolonne Süd', is_active: true, created_at: '2026-01-01T00:00:00Z' },
      ]);
    }
    if (pfad === '/kalender/matrix') return json(matrix);
    if (pfad === '/kalender/mitarbeiter') {
      return json([
        { id: MA_A_ID, name: 'Lukas Becker', kolonne_id: 'kol-1' },
        { id: MA_B_ID, name: 'Anna Monteurin', kolonne_id: 'kol-2' },
      ]);
    }
    if (pfad === '/mitarbeiter') {
      return json([
        { id: MA_A_ID, name: 'Lukas Becker', kolonne_id: 'kol-1', abteilung: 'Hochbau', is_active: true },
        { id: MA_B_ID, name: 'Anna Monteurin', kolonne_id: 'kol-2', abteilung: 'Tiefbau', is_active: true },
      ]);
    }
    if (pfad === '/monatsabschluesse/status') return json({ jahr: 2026, monate: [] });
    if (pfad === '/monatsabschluesse/periode-cockpit') {
      return json({
        jahr: 2026,
        monat: 12,
        festgehalt_schutz_anzahl: 1,
        zeilen: [
          {
            user_id: MA_A_ID,
            name: 'Lukas Becker',
            ist_festgehalt: false,
            employment_type: 'vollzeit',
            arbzg_bestaetigt: false,
            stufe: 'mitarbeiter',
            periode_status: 'OPEN',
            r8_blocker_count: 0,
            r8_blocker_codes: [],
          },
          {
            user_id: MA_B_ID,
            name: 'Anna Monteurin',
            ist_festgehalt: true,
            employment_type: 'vollzeit',
            arbzg_bestaetigt: false,
            stufe: 'mitarbeiter',
            periode_status: 'OPEN',
            r8_blocker_count: 0,
            r8_blocker_codes: [],
          },
        ],
        retro_deltas: [],
      });
    }
    if (pfad === '/analytics/uebersicht') {
      return json({
        zeitraum: { typ: 'monat', label: 'Dezember 2026', von: '2026-12-01', bis: '2026-12-31' },
        summe: {
          soll_stunden: 320,
          ist_stunden: 332.5,
          saldo_stunden: 12.5,
          kumulativ_saldo_stunden: 24,
          urlaub_stunden: 16,
          krank_stunden: 0,
          nacht_stunden: 4,
          sonntag_stunden: 0,
          feiertag_stunden: 0,
          pausen_verstoesse: 0,
          tages_verstoesse: 0,
          ruhezeit_verstoesse: 0,
          mitarbeiter: 2,
          compliance_status: 'gruen',
        },
        serie: [
          { label: 'KW 49', von: '2026-12-01', bis: '2026-12-06', soll_stunden: 160, ist_stunden: 168, saldo_stunden: 8 },
          { label: 'KW 50', von: '2026-12-07', bis: '2026-12-13', soll_stunden: 160, ist_stunden: 164.5, saldo_stunden: 4.5 },
        ],
        kennzahlen: [
          {
            user_id: MA_A_ID,
            name: 'Lukas Becker',
            personalnummer: '1001',
            kolonne_id: 'kol-1',
            soll_stunden: 160,
            ist_stunden: 168,
            saldo_stunden: 8,
            kumulativ_saldo_stunden: 14,
            urlaub_stunden: 0,
            krank_stunden: 0,
            nacht_stunden: 4,
            sonntag_stunden: 0,
            feiertag_stunden: 0,
            pausen_verstoesse: 0,
            tages_verstoesse: 0,
            ruhezeit_verstoesse: 0,
            tage: 20,
            compliance_status: 'gruen',
            warnungen: [],
            jarbschg_verstoesse: 0,
            mutterschutz_aktiv: false,
            schutz_warnungen: [],
          },
        ],
        hinweise: [],
        gesamt_mitarbeiter: 2,
        limit: 100,
        offset: 0,
      });
    }
    if (pfad === '/analytics/zeitkarte' || pfad.startsWith('/analytics/zeitkarte')) {
      return json({
        zeitraum: { typ: 'monat', label: 'Dezember 2026', von: '2026-12-01', bis: '2026-12-31' },
        mitarbeiter: {
          user_id: MA_A_ID,
          name: 'Lukas Becker',
          personalnummer: '1001',
          kolonne_name: 'Kolonne Nord',
          rolle: 'mitarbeiter',
        },
        auswaehlbare_mitarbeiter: [
          { user_id: MA_A_ID, name: 'Lukas Becker', personalnummer: '1001' },
          { user_id: MA_B_ID, name: 'Anna Monteurin', personalnummer: '1002' },
        ],
        tage: [],
        konten: [],
        retro_deltas: [],
        zusammenfassung: {
          soll_stunden: 160,
          ist_stunden: 168,
          saldo_stunden: 8,
          kumulativ_saldo_stunden: 14,
          pausen_minuten: 600,
          pausen_stunden: 10,
          zuschlaege_gesamt_stunden: 0,
          nacht_stunden: 0,
          sonntag_stunden: 0,
          feiertag_stunden: 0,
          urlaub_tage: 0,
          urlaub_stunden: 0,
          krank_mit_lfz_tage: 0,
          krank_mit_lfz_stunden: 0,
          krank_ohne_lfz_tage: 0,
          krank_ohne_lfz_stunden: 0,
          ueberstundenabbau_tage: 0,
          ueberstundenabbau_stunden: 0,
          sonstige_fehlzeit_tage: 0,
          sonstige_fehlzeit_stunden: 0,
          arbeitstage_anzahl: 20,
          compliance_status: 'gruen',
          lohnbuero_hinweis: '',
        },
      });
    }
    if (pfad === '/urlaubskonten/me' && opts.urlaubsFehler500) {
      return json({ detail: 'Datenbank nicht erreichbar' }, 500);
    }
    if (pfad === '/urlaubskonten/matrix') {
      return json({
        von: '2026-12-07',
        bis: '2026-12-20',
        tage: [],
        kolonnen: [],
        betriebsferien: [],
        feiertage: [],
        kollisionen: [],
        zeilen: [],
      });
    }
    if (pfad === '/auftraege') return json([]);
    if (pfad === '/zeitbuchungen/aktiv') return json([]);
    return json([]);
  });
}

async function expectInViewport(locator: Locator, label: string): Promise<void> {
  await expect(locator, `${label} muss sichtbar sein`).toBeVisible();
  const box = await locator.boundingBox();
  expect(box, `${label} BoundingBox`).not.toBeNull();
  const vp = locator.page().viewportSize()!;
  expect(box!.x, `${label} x >= 0`).toBeGreaterThanOrEqual(0);
  expect(box!.y, `${label} y >= 0`).toBeGreaterThanOrEqual(0);
  expect(box!.x + box!.width, `${label} rechts im Viewport`).toBeLessThanOrEqual(vp.width + 1);
  expect(box!.y + box!.height, `${label} unten im Viewport`).toBeLessThanOrEqual(vp.height + 1);
}

async function expectNoHorizontalScroll(page: Page): Promise<void> {
  const dims = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  expect(dims.scrollWidth, 'documentElement.scrollWidth <= clientWidth').toBeLessThanOrEqual(
    dims.clientWidth,
  );
}

test('#59 PresetOnboardingDialog auf Desktop, 393x727 Portrait & 727x393 Querformat', async ({
  browser,
}, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Steuert eigene Viewports');
  const viewports = [
    { name: 'desktop', width: 1440, height: 900 },
    { name: '393x727', width: 393, height: 727 },
    { name: '727x393', width: 727, height: 393 },
  ];

  for (const vp of viewports) {
    const context = await browser.newContext({ viewport: { width: vp.width, height: vp.height } });
    const page = await context.newPage();
    await einloggen(page, ADMIN_USER);
    await stubApi(page, { user: ADMIN_USER, auswahlOffen: true });
    await page.goto('/hinweise');

    const dialog = page.getByRole('dialog');
    await expect(dialog).toBeVisible();
    await expectNoHorizontalScroll(page);

    const bodyOverflow = await page.evaluate(() => document.body.style.overflow);
    expect(bodyOverflow).toBe('hidden');

    await expectInViewport(dialog.getByRole('button', { name: 'Dialog schließen' }), `Schließen (${vp.name})`);
    await expectInViewport(dialog.getByRole('button', { name: 'Später' }), `Später (${vp.name})`);
    await expectInViewport(
      dialog.getByRole('button', { name: 'Branche übernehmen' }),
      `Branche übernehmen (${vp.name})`,
    );

    await page.screenshot({
      path: path.join(AUSGABE, `wave3-59-onboarding-${vp.name}.png`),
      fullPage: false,
    });
    await context.close();
  }
});

test('#60 & #65 TeamMatrix (/kalender) ohne Horizontal-Overflow + Zell-Tap Detail-Leiste', async ({
  browser,
}, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Steuert eigene Viewports');
  for (const vp of [
    { name: 'desktop', width: 1440, height: 900, mobil: false },
    { name: '390x844', width: 390, height: 844, mobil: true },
    { name: '393x727', width: 393, height: 727, mobil: true },
  ]) {
    const context = await browser.newContext({ viewport: { width: vp.width, height: vp.height } });
    const page = await context.newPage();
    await einloggen(page, ADMIN_USER);
    await stubApi(page, { user: ADMIN_USER });
    await page.goto('/kalender');

    await expect(page.locator('table').getByText('Lukas Becker', { exact: true })).toBeVisible();
    await expectNoHorizontalScroll(page);

    if (vp.mobil) {
      await expectInViewport(page.getByTestId('mobile-bottom-nav'), `Bottom-Nav (${vp.name})`);
    }

    const zelleBtn = page.getByTestId(`team-matrix-zelle-${MA_A_ID}-2026-12-03`);
    await zelleBtn.click();

    const detail = page.getByTestId('team-matrix-zell-details');
    await expect(detail).toBeVisible();
    await expect(detail).toContainText('Pause um 15 Min. unterschritten');
    await expect(detail).toContainText('Tageshöchstarbeitszeit >10 Std. prüfen');
    await expect(detail).toContainText('Offener Korrekturantrag #K-402');
    await expectNoHorizontalScroll(page);

    await page.screenshot({
      path: path.join(AUSGABE, `wave3-60-65-kalender-${vp.name}.png`),
      fullPage: true,
    });

    await detail.getByRole('button', { name: 'Details schließen' }).click();
    await expect(detail).toHaveCount(0);
    await context.close();
  }
});

test('#61 DashboardPage ohne Doppelung & nur sichtbare Steuerelemente im Leitfaden', async ({
  browser,
}, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Steuert eigene Viewports');
  for (const vp of [
    { name: 'desktop', width: 1440, height: 900 },
    { name: '390x844', width: 390, height: 844 },
  ]) {
    const context = await browser.newContext({ viewport: { width: vp.width, height: vp.height } });
    const page = await context.newPage();
    await einloggen(page, MA_USER);
    await stubApi(page, { user: MA_USER });
    await page.goto('/dashboard');

    await expect(page.getByTestId('assigned-erfassungsmodus-banner')).toBeVisible();
    await expect(page.getByText(/Zugewiesener Erfassungsmodus:/)).toHaveCount(1);
    await expect(page.getByText(/Zugewiesener Buchungsmodus:/)).toHaveCount(0);

    await page.getByRole('button', { name: 'Wie funktioniert dieser Bereich?' }).click();
    await expect(page.getByText(/Starten Sie den Arbeitstag über „Arbeit starten \(Kommen\)“/)).toBeVisible();
    await expectNoHorizontalScroll(page);

    await page.screenshot({
      path: path.join(AUSGABE, `wave3-61-dashboard-${vp.name}.png`),
      fullPage: true,
    });
    await context.close();
  }
});

test('#63 MonatsabschlussPage: Per-Zeile ArbZG-Check vor Prüfen (Zeile A schaltet Zeile B nicht frei)', async ({
  browser,
}, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Steuert eigene Viewports');
  for (const vp of [
    { name: 'desktop', width: 1440, height: 900, prefix: 'd6' },
    { name: '390x844', width: 390, height: 844, prefix: 'd6-mobil' },
  ]) {
    const context = await browser.newContext({ viewport: { width: vp.width, height: vp.height } });
    const page = await context.newPage();
    await einloggen(page, ADMIN_USER);
    await stubApi(page, { user: ADMIN_USER });
    await page.goto('/monatsabschluss');

    const checkA = page.getByTestId(`${vp.prefix}-arbzg-check-${MA_A_ID}-12`);
    const pruefenA = page.getByTestId(`${vp.prefix}-pruefen-btn-${MA_A_ID}-12`);
    const checkB = page.getByTestId(`${vp.prefix}-arbzg-check-${MA_B_ID}-12`);
    const pruefenB = page.getByTestId(`${vp.prefix}-pruefen-btn-${MA_B_ID}-12`);

    await expect(pruefenA).toBeDisabled();
    await expect(pruefenB).toBeDisabled();

    await checkA.check();
    await expect(pruefenA).toBeEnabled();
    await expect(checkB).not.toBeChecked();
    await expect(pruefenB).toBeDisabled();
    await expectNoHorizontalScroll(page);

    await page.screenshot({
      path: path.join(AUSGABE, `wave3-63-monatsabschluss-${vp.name}.png`),
      fullPage: true,
    });
    await context.close();
  }
});

test('#64 Auswertung Gesamtübersicht & #56 Urlaubskonto Fehleranzeige', async ({
  browser,
}, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop', 'Steuert eigene Viewports');
  for (const vp of [
    { name: 'desktop', width: 1440, height: 900 },
    { name: '390x844', width: 390, height: 844 },
  ]) {
    const context = await browser.newContext({ viewport: { width: vp.width, height: vp.height } });
    const page = await context.newPage();
    await einloggen(page, ADMIN_USER);
    await stubApi(page, { user: ADMIN_USER, urlaubsFehler500: true });
    await page.goto('/auswertung');

    const tabUebersicht = page.getByTestId('analytics-tab-uebersicht');
    await expect(tabUebersicht).toBeVisible();
    await tabUebersicht.click();
    await expect(page.getByText('Ist-Stunden')).toBeVisible();

    const bodyText = await page.locator('body').innerText();
    expect(bodyText).not.toContain('Ollama');
    expect(bodyText).not.toContain('Gemma 3');
    expect(bodyText).not.toContain('/api/v1/analytics/*');
    await expectNoHorizontalScroll(page);

    await page.screenshot({
      path: path.join(AUSGABE, `wave3-64-auswertung-${vp.name}.png`),
      fullPage: true,
    });

    // #56 Querverbindung: 500-Fehler auf /urlaubskonto darf kein "noch kein individuelles Urlaubskonto" zeigen
    await page.goto('/urlaubskonto');
    await expect(page.getByText(/Urlaubskonto konnte nicht geladen werden/)).toBeVisible();
    await expect(page.getByText(/noch kein individuelles Urlaubskonto angelegt/)).toHaveCount(0);
    await expectNoHorizontalScroll(page);
    await context.close();
  }
});
