/**
 * Regression Guard (Wave 5D): prüft kritische Theme-Varianten-, Farbpreset- und
 * Hell/Dunkel-Kombinationen über Hauptansichten hinweg auf 0 WCAG-Kontrastverstöße
 * sowie 0 ungeschützte Hell-Pastell-Flächen im Dark-/Graphite-Modus.
 */
import { test, expect, type Page } from '@playwright/test';
import { kontrastVerstoesse } from './kontrast-audit';

const TENANT = '87654321-4321-4321-4321-210987654321';
const ADMIN_ID = '12345678-1234-1234-1234-123456789013';
const MA_ID = '12345678-1234-1234-1234-123456789012';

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
  id: MA_ID,
  email: 'lukas@demo.local',
  vorname: 'Lukas',
  nachname: 'Becker',
  rolle: 'mitarbeiter',
  erfassungsmodus: 'kommen_gehen',
  tenant_id: TENANT,
  erfasst_eigene_zeit: true,
};

async function installThemeMatrixMock(
  page: Page,
  user: typeof ADMIN_USER | typeof MA_USER,
  getBranding: () => Record<string, unknown>
): Promise<void> {
  await page.route('**/api/v1/**', async (route) => {
    const req = route.request();
    const pfad = new URL(req.url()).pathname.replace('/api/v1', '');
    const json = (data: unknown, status = 200) =>
      route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(data) });

    if (req.method() === 'OPTIONS') return route.fulfill({ status: 204 });
    if (pfad === '/auth/me') return json(user);
    if (pfad === '/auth/demo-status') return json({ demo_mode: false, sandbox_active: false });
    if (pfad === '/branding' || pfad === '/settings/branding') return json(getBranding());
    if (pfad === '/branchen/einstellungen') {
      return json({
        preset: 'bau_handwerk',
        preset_name: 'Bau & Handwerk',
        flags: { kolonnen: true, maschinen: true, gaeb: true, schichtplan: true, stempeluhr: true, stundenzettel: true, kiosk: true, zertifikate: true, auftragsbuchung: true },
        ueberschrieben: {},
        auswahl_offen: false,
      });
    }
    if (pfad === '/settings/mail') return json({ quelle: 'mandant', smtp_host: 'mail.firma.de', smtp_port: 587, smtp_user: 'noreply@firma.de', smtp_from: 'noreply@firma.de', smtp_security: 'starttls', passwort_gesetzt: true, updated_at: null, unverschluesselt_erlaubt: false });
    if (pfad === '/settings/mindestlohn') return json({ mindestlohn_eur: '12.82', wirksam_eur: '12.82', quelle: 'mandant' });
    if (pfad === '/settings/horizont' || pfad === '/planung/einstellungen') return json({ horizont_tage: 28, sichtbarkeits_horizont_tage: 28, kolonne_id: null });
    if (pfad === '/settings/mfa-policy') return json({ mfa_pflicht_aktiv: false, mfa_pflicht_alle_rollen: false, mfa_pflicht_rollen: [] });
    if (pfad === '/auth/mfa/status') return json({ enabled: true, pflicht: false, pflicht_rollen: [] });
    if (pfad === '/auth/passkeys') return json([]);
    if (pfad === '/settings/aussendienst') return json({ aussendienst_pro_aktiv: true, presets: [] });
    if (pfad === '/settings/gps') return json({ gps_addon_aktiv: false, gps_modus: 'optional', gps_default_radius_green_m: 100, gps_default_radius_yellow_m: 300, gps_max_accuracy_m: 150, gps_retention_days: 90, gps_sichtbar_admin: true, gps_sichtbar_zentral_hr: true, gps_sichtbar_abteilungsleiter: true, gps_sichtbar_mitarbeiter_eigene: true });
    if (pfad === '/gps/policy') return json({ gps_addon_aktiv: false, gps_modus: 'aus', effective_enabled: false, default_radius_green_m: 150, default_radius_yellow_m: 300, max_accuracy_m: 100, can_view_own_map: false, can_view_team_map: false });
    if (pfad === '/settings/arbzg') return json({ arbzg_zeitzone: 'Europe/Berlin' });
    if (pfad === '/settings/clock-drift') return json({ clock_drift_warn_sec: 120, clock_drift_block_sec: 600 });
    if (pfad === '/settings/zeitquelle') return json({ zeitquelle_modus: 'system', ntp_hosts: ['pool.ntp.org'] });
    if (pfad === '/vma/aktualitaet') {
      return json({
        status: 'bestaetigt', bezugsdatum: '2026-12-08', bezugsjahr: 2026, bestaetigt: true, geladen: true, veraltet: false,
        warnung: '', hinweis: 'BMF-Stand 2026 bestätigt', stand_jahr: 2026, bmf_schreiben_datum: '2025-12-05',
        stand_datum: '2026-01-01', gueltig_ab: '2026-01-01', quelle_url: null, quelle_hinweis: 'Standard',
        quelle_typ: 'fixture', kennung: '2026-01', pruefsumme: 'abc123', bestaetigt_am: '2026-01-02T10:00:00Z',
        bestaetigt_von: 'Admin', jahre: [], abschnitte: [], fallback: false,
      });
    }
    if (pfad === '/aussendienst/vma-pauschalen') {
      const akt = {
        status: 'bestaetigt', bezugsdatum: '2026-12-08', bezugsjahr: 2026, bestaetigt: true, geladen: true, veraltet: false,
        warnung: '', hinweis: 'BMF-Stand 2026 bestätigt', stand_jahr: 2026, bmf_schreiben_datum: '2025-12-05',
        stand_datum: '2026-01-01', gueltig_ab: '2026-01-01', quelle_url: null, quelle_hinweis: 'Standard',
        quelle_typ: 'fixture', kennung: '2026-01', pruefsumme: 'abc123', bestaetigt_am: '2026-01-02T10:00:00Z',
        bestaetigt_von: 'Admin', jahre: [], abschnitte: [], fallback: false,
      };
      return json({
        bmf_aktualitaet: akt,
        version: { kennung: '2026-01', gueltig_ab: '2026-01-01', stand_datum: '2026-01-01', quelle_hinweis: 'Standard', quelle_url: null, quelle_typ: 'fixture', pruefsumme: 'abc123', importiert_am: null, ist_standard: true },
        pauschalen: [], versionen: [], bestaetigungen: [], quelle_konfiguriert: false,
      });
    }
    if (pfad === '/analytics/zeitkarte') {
      return json({
        zeitraum: { typ: 'monat', label: 'Dezember 2026', von: '2026-12-01', bis: '2026-12-31' },
        mitarbeiter: { user_id: MA_ID, name: 'Lukas Becker', personalnummer: '1001', kolonne_name: 'Kolonne Nord', rolle: 'mitarbeiter', ist_festgehalt: false, employment_type: 'vollzeit' },
        auswaehlbare_mitarbeiter: [{ user_id: MA_ID, name: 'Lukas Becker', personalnummer: '1001' }],
        tage: [{ datum: '2026-12-01', wochentag: 'Di', ist_wochenende: false, ist_feiertag: false, feiertag_name: null, kommen: '07:30', gehen: '16:00', pause_minuten: 30, soll_stunden: 8, ist_stunden: 8, saldo_stunden: 0, nacht_stunden: 0, sonntag_stunden: 0, feiertag_stunden: 0, status_typ: 'arbeit', status_kuerzel: 'A', status_label: 'Arbeitstag', lohn_wertung: 'Regel', hinweise: [] }],
        konten: [{ key: 'soll', label: 'Sollstunden', enabled: true, wert: '160,00 h', ampel: 'gruen' }],
        retro_deltas: [],
        zusammenfassung: { soll_stunden: 160, ist_stunden: 168.5, saldo_stunden: 8.5, kumulativ_saldo_stunden: 14.5, pausen_minuten: 600, pausen_stunden: 10, zuschlaege_gesamt_stunden: 4, nacht_stunden: 4, sonntag_stunden: 0, feiertag_stunden: 0, urlaub_tage: 1, urlaub_stunden: 8, krank_mit_lfz_tage: 0, krank_mit_lfz_stunden: 0, krank_ohne_lfz_tage: 0, krank_ohne_lfz_stunden: 0, ueberstundenabbau_tage: 0, ueberstundenabbau_stunden: 0, sonstige_fehlzeit_tage: 0, sonstige_fehlzeit_stunden: 0, arbeitstage_anzahl: 20, compliance_status: 'gruen', lohnbuero_hinweis: 'Freigegeben' },
      });
    }
    if (pfad === '/hinweise/zaehler') return json({ warnung: 1, kritisch: 0 });
    if (pfad === '/notifications/live-alerts') return json({ worked_today_min: 480, alerts: [] });
    if (pfad === '/teams' || pfad === '/kolonnen' || pfad === '/kalender/mitarbeiter' || pfad === '/mitarbeiter') {
      return json([]);
    }
    if (pfad === '/korrekturen/inbox/zaehler') return json({ offen: 1, rueckfrage: 0, gesamt_offen: 1 });
    if (pfad === '/time-entries/status' || pfad === '/zeiterfassung/meine/status') {
      return json({ is_clocked_in: false, current_entry: null, status: 'nicht_gestempelt' });
    }
    if (pfad === '/zeiterfassung/history' || pfad === '/time-entries' || pfad === '/time-entries/today') {
      return json([
        { id: 'e-1', typ: 'kommen', timestamp: '2026-12-08T07:30:00+01:00', timestamp_gerundet: '2026-12-08T07:30:00+01:00', notiz: 'Baustelle Nord', user_id: MA_ID, is_manual: false, created_at: '2026-12-08T07:30:00+01:00', herkunft: 'stempel' },
        { id: 'e-2', typ: 'pause_start', timestamp: '2026-12-08T12:00:00+01:00', timestamp_gerundet: '2026-12-08T12:00:00+01:00', notiz: null, user_id: MA_ID, is_manual: false, created_at: '2026-12-08T12:00:00+01:00', herkunft: 'stempel' },
        { id: 'e-3', typ: 'pause_ende', timestamp: '2026-12-08T12:30:00+01:00', timestamp_gerundet: '2026-12-08T12:30:00+01:00', notiz: null, user_id: MA_ID, is_manual: false, created_at: '2026-12-08T12:30:00+01:00', herkunft: 'stempel' },
        { id: 'e-4', typ: 'dienstgang', timestamp: '2026-12-08T14:00:00+01:00', timestamp_gerundet: '2026-12-08T14:00:00+01:00', notiz: 'Abholung', user_id: MA_ID, is_manual: true, created_at: '2026-12-08T14:05:00+01:00', herkunft: 'korrektur' },
        { id: 'e-5', typ: 'gehen', timestamp: '2026-12-08T16:15:00+01:00', timestamp_gerundet: '2026-12-08T16:15:00+01:00', notiz: null, user_id: MA_ID, is_manual: false, created_at: '2026-12-08T16:15:00+01:00', herkunft: 'stempel' },
      ]);
    }
    if (pfad === '/zeiterfassung/server-zeit') {
      return json({ server_utc: '2026-12-08T09:30:00Z', timezone: 'Europe/Berlin', offset_minutes: 60, dst_active: false });
    }
    if (pfad === '/kalender/matrix') {
      const zelle = (status: string, netto = 0, extra: Record<string, unknown> = {}) => ({
        status,
        netto_stunden: netto,
        pausen_minuten: netto > 6 ? 30 : 0,
        fehlbuchungen: [],
        hinweise: [],
        export_gesperrt: false,
        export_sperre_grund: null,
        korrektur_offen: 0,
        ...extra,
      });
      return json({
        von_datum: '2026-12-01',
        bis_datum: '2026-12-04',
        tage: [
          { datum: '2026-12-01', wochentag: 'Di', ist_wochenende: false, ist_feiertag: false, feiertag: null, ist_heute: false },
          { datum: '2026-12-02', wochentag: 'Mi', ist_wochenende: false, ist_feiertag: false, feiertag: null, ist_heute: false },
          { datum: '2026-12-04', wochentag: 'Fr', ist_wochenende: false, ist_feiertag: true, feiertag: 'Test-Feiertag', ist_heute: true },
        ],
        mitarbeiter: [
          {
            id: 'm-1',
            name: 'Max Mustermann',
            kolonne_id: null,
            kolonne_name: 'Kolonne Nord',
            tage: {
              '2026-12-01': zelle('vollstaendig', 7.5),
              '2026-12-02': zelle('arbzg', 10.5, { hinweise: ['ArbZG §3'] }),
              '2026-12-04': zelle('abwesend', 0),
            },
          },
        ],
        legende: {
          vollstaendig: { label: 'Vollständig', ton: 'gruen', beschreibung: 'Arbeitszeit und Pausen gebucht' },
          offen: { label: 'Offene Schicht', ton: 'blau', beschreibung: 'Kommen ohne Gehen' },
          unvollstaendig: { label: 'Unvollständig', ton: 'orange', beschreibung: 'Stempel ohne Gegenstück' },
          arbzg: { label: 'ArbZG-Verstoß', ton: 'rot', beschreibung: 'Tageshöchstzeit verletzt' },
          fehlt: { label: 'Fehlbuchung', ton: 'rot', beschreibung: 'Arbeitstag ohne Stempel' },
          abwesend: { label: 'Abwesend', ton: 'violett', beschreibung: 'Urlaub oder Krank' },
          frei: { label: 'Frei', ton: 'grau', beschreibung: 'Wochenende oder Feiertag' },
          zukunft: { label: 'Zukunft', ton: 'grau', beschreibung: 'Tag nach heute' },
        },
        generiert_am: '2026-12-08T12:00:00Z',
      });
    }
    if (pfad === '/analytics/uebersicht') {
      return json({
        zeitraum: { typ: 'monat', label: 'Dezember 2026', von: '2026-12-01', bis: '2026-12-31' },
        kennzahlen: [
          { user_id: MA_ID, name: 'Lukas Becker', personalnummer: '1001', kolonne_id: 'k-1', soll_stunden: 160, ist_stunden: 168.5, saldo_stunden: 8.5, kumulativ_saldo_stunden: 14.5, urlaub_stunden: 8, krank_stunden: 0, nacht_stunden: 4, sonntag_stunden: 0, feiertag_stunden: 0, pausen_verstoesse: 0, tages_verstoesse: 0, ruhezeit_verstoesse: 0, tage: 20, compliance_status: 'gruen', warnungen: [], jarbschg_verstoesse: 0, mutterschutz_aktiv: false, schutz_warnungen: [] },
          { user_id: 'm-2', name: 'Erika Beispiel', personalnummer: '1002', kolonne_id: 'k-1', soll_stunden: 160, ist_stunden: 152, saldo_stunden: -8, kumulativ_saldo_stunden: -4, urlaub_stunden: 0, krank_stunden: 8, nacht_stunden: 0, sonntag_stunden: 0, feiertag_stunden: 0, pausen_verstoesse: 1, tages_verstoesse: 0, ruhezeit_verstoesse: 0, tage: 19, compliance_status: 'gelb', warnungen: ['1x Pausenpflicht'], jarbschg_verstoesse: 0, mutterschutz_aktiv: false, schutz_warnungen: ['Unter 18'] },
          { user_id: 'm-3', name: 'Jonas Muster', personalnummer: '1003', kolonne_id: 'k-2', soll_stunden: 160, ist_stunden: 176, saldo_stunden: 16, kumulativ_saldo_stunden: 22, urlaub_stunden: 0, krank_stunden: 0, nacht_stunden: 6, sonntag_stunden: 4, feiertag_stunden: 0, pausen_verstoesse: 1, tages_verstoesse: 2, ruhezeit_verstoesse: 0, tage: 21, compliance_status: 'rot', warnungen: ['ArbZG §3'], jarbschg_verstoesse: 0, mutterschutz_aktiv: false, schutz_warnungen: [] },
        ],
        summe: { soll_stunden: 480, ist_stunden: 496.5, saldo_stunden: 16.5, kumulativ_saldo_stunden: 32.5, urlaub_stunden: 8, krank_stunden: 8, nacht_stunden: 10, sonntag_stunden: 4, feiertag_stunden: 0, pausen_verstoesse: 2, tages_verstoesse: 2, ruhezeit_verstoesse: 0, mitarbeiter: 3, compliance_status: 'gelb' },
        serie: [{ label: 'KW 49', von: '2026-11-30', bis: '2026-12-06', soll_stunden: 120, ist_stunden: 124, saldo_stunden: 4 }],
        hinweise: ['2 Verstöße'],
        gesamt_mitarbeiter: 3, limit: 100, offset: 0,
      });
    }
    return json({});
  });
}

const MATRIX_SLICE = [
  { ui_variant: 'werkbank_klar', theme_preset: 'buero_smaragd', colorMode: 'light' },
  { ui_variant: 'werkbank_klar', theme_preset: 'buero_smaragd', colorMode: 'dark' },
  { ui_variant: 'saas_modern', theme_preset: 'buero_smaragd', colorMode: 'light' },
  { ui_variant: 'saas_modern', theme_preset: 'industrie_blau', colorMode: 'dark' },
  { ui_variant: 'leitstand_kompakt', theme_preset: 'bau_orange', colorMode: 'light' },
  { ui_variant: 'kontrast_barrierefrei', theme_preset: 'obsidian_gold', colorMode: 'dark' },
  { ui_variant: 'brushed_graphite', theme_preset: 'buero_smaragd', colorMode: 'dark' },
  { ui_variant: 'brushed_graphite', theme_preset: 'bau_orange', colorMode: 'dark' },
] as const;

test.describe('Theme Matrix WCAG Regression Gate (Wave 5D)', () => {
  test.use({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' });

  for (const combo of MATRIX_SLICE) {
    test(`${combo.ui_variant} × ${combo.theme_preset} (${combo.colorMode}) hält 0 WCAG-Kontrastverstöße`, async ({ browser }) => {
      test.setTimeout(60_000);
      const activeBranding: Record<string, unknown> = {
        theme_preset: combo.theme_preset,
        brand_accent_hex: null,
        brand_name_override: null,
        ui_variant: combo.ui_variant,
      };

      const adminCtx = await browser.newContext({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block', reducedMotion: 'reduce' });
      const adminPage = await adminCtx.newPage();
      await installThemeMatrixMock(adminPage, ADMIN_USER, () => activeBranding);
      await adminPage.addInitScript(({ u, b, m, t }) => {
        localStorage.setItem('timestamps_access_token', 'audit-token');
        localStorage.setItem('auth-storage', JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 }));
        localStorage.setItem('timestamps_color_mode', m);
        localStorage.setItem(`timestamps_tenant_branding:${t}`, JSON.stringify(b));
      }, { u: ADMIN_USER, b: activeBranding, m: combo.colorMode, t: TENANT });

      const maCtx = await browser.newContext({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block', reducedMotion: 'reduce' });
      const maPage = await maCtx.newPage();
      await installThemeMatrixMock(maPage, MA_USER, () => activeBranding);
      await maPage.addInitScript(({ u, b, m, t }) => {
        localStorage.setItem('timestamps_access_token', 'audit-token');
        localStorage.setItem('auth-storage', JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 }));
        localStorage.setItem('timestamps_color_mode', m);
        localStorage.setItem(`timestamps_tenant_branding:${t}`, JSON.stringify(b));
      }, { u: MA_USER, b: activeBranding, m: combo.colorMode, t: TENANT });

      try {
        await adminPage.goto('/einstellungen', { waitUntil: 'domcontentloaded' });
        await adminPage.getByTestId('design-branding-card').waitFor({ state: 'visible' });
        await adminPage.locator('[data-testid="zeitquelle-test-btn"]:not(:disabled)').waitFor({ state: 'visible', timeout: 2000 }).catch(() => {});
        expect(await kontrastVerstoesse(adminPage, 'header'), 'header').toEqual([]);
        expect(await kontrastVerstoesse(adminPage, '[data-testid="design-branding-card"]'), 'design card').toEqual([]);

        await adminPage.goto('/kalender?ansicht=matrix', { waitUntil: 'domcontentloaded' });
        await adminPage.locator('table').getByText('Max Mustermann').first().waitFor({ state: 'visible' });
        expect(await kontrastVerstoesse(adminPage, 'main'), '/kalender').toEqual([]);

        await adminPage.goto('/auswertung', { waitUntil: 'domcontentloaded' });
        await adminPage.getByTestId('analytics-tab-uebersicht').waitFor({ state: 'visible' });
        await adminPage.getByTestId('analytics-tab-uebersicht').click();
        await adminPage.locator('table').getByText('Erika Beispiel').first().waitFor({ state: 'visible' });
        expect(await kontrastVerstoesse(adminPage, 'main'), '/auswertung').toEqual([]);

        await maPage.goto('/dashboard', { waitUntil: 'domcontentloaded' });
        await maPage.getByTestId('assigned-erfassungsmodus-banner').waitFor({ state: 'visible' });
        expect(await kontrastVerstoesse(maPage, 'body'), '/dashboard').toEqual([]);
      } finally {
        await adminCtx.close();
        await maCtx.close();
      }
    });
  }
});
