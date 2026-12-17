/**
 * Fixtures fuer den MS11-Visual-Proof.
 *
 * Alle Daten sind erfunden, aber in Form und Bedeutung identisch mit den
 * echten API-Antworten (app/schemas/cockpit.py, app/schemas/kalender.py,
 * app/routers/auth.py). Damit zeigen die Screenshots die echten
 * Komponenten mit realistischen Zustaenden.
 */
import type { Page } from '@playwright/test';

const TENANT = '87654321-4321-4321-4321-210987654321';
const USER = '12345678-1234-1234-1234-123456789013';
const MITARBEITER = '12345678-1234-1234-1234-123456789012';

/** Backoffice-Admin: MS 11 — kein Stempel-Flag, kein Stempelbereich. */
export const ADMIN_USER = {
  id: USER,
  email: 'admin@demo.local',
  vorname: 'Rita',
  nachname: 'Sachbearbeitung',
  rolle: 'admin',
  tenant_id: TENANT,
  erfasst_eigene_zeit: false,
};

/** Feldrolle: darf stempeln. */
export const MA_MITARBEITER_USER = {
  id: MITARBEITER,
  email: 'lukas@demo.local',
  vorname: 'Lukas',
  nachname: 'Becker',
  rolle: 'mitarbeiter',
  tenant_id: TENANT,
  erfasst_eigene_zeit: true,
};

export const EINSTELLUNGEN = {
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
  preset_gewaehlt_am: '2026-12-01T09:00:00+01:00',
};

/** Antwort von GET /cockpit/kpi (MS 11). */
export const KPI = {
  stand: '2026-12-09T08:12:44+01:00',
  mitarbeiter: { gesamt: 9, aktiv: 9, heute_im_dienst: 6, heute_offen: 2 },
  heute: { gekommen: 6, gegangen: 4, offene_schichten: 2 },
  antraege: { offen: 3, krank: 1 },
  korrekturen: { offen: 2, rueckfrage: 1 },
  monatsabschluss: { stufe: 'vorgesetzt', stufe_nummer: 2, abgeschlossen: 5, gesamt: 9 },
  audit: { integritaet_prozent: 100, eintraege: 1842 },
  ueberstunden_stunden: 12.4,
  urlaub: { offene_antraege_tage: 9, resturlaub_tage: 143.5 },
  export: { gesperrt: true, letzter_lauf: '2026-12-08T02:00:00+01:00' },
  hinweise: { offen: 4 },
  fehler: [],
};

const TAGE = [
  { datum: '2026-12-07', wochentag: 'Mo', ist_wochenende: false, ist_feiertag: false, feiertag: null, ist_heute: false },
  { datum: '2026-12-08', wochentag: 'Di', ist_wochenende: false, ist_feiertag: false, feiertag: null, ist_heute: false },
  { datum: '2026-12-09', wochentag: 'Mi', ist_wochenende: false, ist_feiertag: false, feiertag: null, ist_heute: true },
  { datum: '2026-12-10', wochentag: 'Do', ist_wochenende: false, ist_feiertag: false, feiertag: null, ist_heute: false },
  { datum: '2026-12-11', wochentag: 'Fr', ist_wochenende: false, ist_feiertag: false, feiertag: null, ist_heute: false },
  { datum: '2026-12-12', wochentag: 'Sa', ist_wochenende: true, ist_feiertag: false, feiertag: null, ist_heute: false },
  { datum: '2026-12-13', wochentag: 'So', ist_wochenende: true, ist_feiertag: false, feiertag: null, ist_heute: false },
];

function zelle(
  status: string,
  netto: number,
  extra: Partial<Record<string, unknown>> = {},
): Record<string, unknown> {
  return {
    status,
    netto_stunden: netto,
    pausen_minuten: 30,
    fehlbuchungen: [],
    hinweise: [],
    export_gesperrt: false,
    export_sperre_grund: null,
    korrektur_offen: 0,
    ...extra,
  };
}

export const MATRIX = {
  von_datum: '2026-12-07',
  bis_datum: '2026-12-13',
  tage: TAGE,
  mitarbeiter: [
    {
      id: MITARBEITER,
      name: 'Lukas Becker',
      kolonne_id: '44444444-4444-4444-4444-444444444444',
      kolonne_name: 'Hochbau Team Nord',
      tage: {
        '2026-12-07': zelle('vollstaendig', 8.5),
        '2026-12-08': zelle('vollstaendig', 8.5),
        '2026-12-09': zelle('offen', 6.5),
        '2026-12-10': zelle('vollstaendig', 8.5),
        '2026-12-11': zelle('vollstaendig', 7.5),
        '2026-12-12': zelle('frei', 0),
        '2026-12-13': zelle('frei', 0),
      },
    },
    {
      id: '55555555-5555-5555-5555-555555555555',
      name: 'Anna Schmidt',
      kolonne_id: '44444444-4444-4444-4444-444444444444',
      kolonne_name: 'Hochbau Team Nord',
      tage: {
        '2026-12-07': zelle('vollstaendig', 8),
        '2026-12-08': zelle('unvollstaendig', 7),
        '2026-12-09': zelle('vollstaendig', 8),
        '2026-12-10': zelle('abwesend', 0, { hinweise: ['Urlaub genehmigt'] }),
        '2026-12-11': zelle('vollstaendig', 8),
        '2026-12-12': zelle('frei', 0),
        '2026-12-13': zelle('frei', 0),
      },
    },
    {
      id: '66666666-6666-6666-6666-666666666666',
      name: 'Jan Hoffmann',
      kolonne_id: '77777777-7777-7777-7777-777777777777',
      kolonne_name: 'Tiefbau Team Süd',
      tage: {
        '2026-12-07': zelle('vollstaendig', 9),
        '2026-12-08': zelle('arbzg', 9.5, { fehlbuchungen: ['Ruhezeitverstoß'] }),
        '2026-12-09': zelle('vollstaendig', 8.5),
        '2026-12-10': zelle('vollstaendig', 8),
        '2026-12-11': zelle('vollstaendig', 8),
        '2026-12-12': zelle('frei', 0),
        '2026-12-13': zelle('frei', 0),
      },
    },
  ],
  legende: {
    vollstaendig: { label: 'Vollständig', ton: 'gruen', beschreibung: 'Schicht vollständig erfasst' },
    offen: { label: 'Offen', ton: 'blau', beschreibung: 'Schicht noch nicht abgeschlossen' },
    unvollstaendig: { label: 'Unvollständig', ton: 'orange', beschreibung: 'Pausen oder Zeiten fehlen' },
    arbzg: { label: 'ArbZG-Verstoß', ton: 'rot', beschreibung: 'Ruhezeit oder Höchstarbeitszeit verletzt' },
    fehlt: { label: 'Fehlt', ton: 'rot', beschreibung: 'Keine Erfassung am Tag' },
    abwesend: { label: 'Abwesend', ton: 'violett', beschreibung: 'Genehmigte Abwesenheit' },
    frei: { label: 'Frei', ton: 'grau', beschreibung: 'Kein Arbeitstag' },
    zukunft: { label: 'Zukunft', ton: 'grau', beschreibung: 'Tag liegt in der Zukunft' },
  },
  generiert_am: '2026-12-09T08:12:44+01:00',
};

export const MITARBEITER_OPTIONEN = [
  { id: MITARBEITER, name: 'Lukas Becker', kolonne_id: '44444444-4444-4444-4444-444444444444' },
  { id: '55555555-5555-5555-5555-555555555555', name: 'Anna Schmidt', kolonne_id: '44444444-4444-4444-4444-444444444444' },
  { id: '66666666-6666-6666-6666-666666666666', name: 'Jan Hoffmann', kolonne_id: '77777777-7777-7777-7777-777777777777' },
];

export const HINWEISE_UEBERSICHT = {
  hinweise: [],
  zaehler: { warnung: 3, kritisch: 1 },
  regeln: {},
  zeitpunkt: '2026-12-09T08:12:44+01:00',
};

/** Zeitraeume der Historie (eigene Zeiten). */
export const HISTORIE = [
  {
    id: 'e1',
    typ: 'kommen',
    timestamp: '2026-12-09T07:00:00+01:00',
    timestamp_gerundet: '2026-12-09T07:00:00+01:00',
    notiz: null,
    user_id: MITARBEITER,
    is_manual: false,
    created_at: '2026-12-09T07:00:00+01:00',
  },
  {
    id: 'e2',
    typ: 'pause_start',
    timestamp: '2026-12-09T12:00:00+01:00',
    timestamp_gerundet: '2026-12-09T12:00:00+01:00',
    notiz: null,
    user_id: MITARBEITER,
    is_manual: false,
    created_at: '2026-12-09T12:00:00+01:00',
  },
  {
    id: 'e3',
    typ: 'pause_ende',
    timestamp: '2026-12-09T12:30:00+01:00',
    timestamp_gerundet: '2026-12-09T12:30:00+01:00',
    notiz: null,
    user_id: MITARBEITER,
    is_manual: false,
    created_at: '2026-12-09T12:30:00+01:00',
  },
];

export type Antworten = {
  user?: typeof ADMIN_USER;
  kpi?: typeof KPI;
  matrix?: typeof MATRIX;
  hinweise?: typeof HINWEISE_UEBERSICHT;
};

/** Die 6 Anzeigenamen der Navigationsgruppen (Quelle: src/layouts/navItems.ts). */
export const GRUPPEN_LABELS = [
  'Übersicht & Inbox',
  'Disposition & Einsatz',
  'Aufträge & Baustellen-Akte',
  'Zeitkarten & Lohn',
  'Mitarbeiter & Modelle',
  'Compliance & System',
];

/**
 * API-Stub fuer alle /api/v1-Aufrufe. Unbekannte Pfade bekommen eine
 * leere Antwort, damit die App nicht in einen Fehler laeuft.
 */
export async function api(page: Page, varianten: Antworten = {}): Promise<void> {
  const user = varianten.user ?? ADMIN_USER;
  const kpi = varianten.kpi ?? KPI;
  const matrix = varianten.matrix ?? MATRIX;
  const hinweise = varianten.hinweise ?? HINWEISE_UEBERSICHT;

  await page.route('**/api/v1/**', async (route) => {
    const anfrage = route.request();
    const pfad = new URL(anfrage.url()).pathname.replace('/api/v1', '');
    const json = (daten: unknown, status = 200) =>
      route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(daten) });

    if (pfad === '/auth/me') return json(user);
    if (pfad === '/auth/demo-status') return json({ demo_mode: false });
    if (pfad === '/branding') return json({ theme_preset: 'bau_orange', ui_variant: 'werkbank_klar' });
    if (pfad === '/branchen/einstellungen') return json(EINSTELLUNGEN);
    if (pfad === '/cockpit/kpi') return json(kpi);
    if (pfad === '/kalender/matrix') return json(matrix);
    if (pfad === '/kalender/mitarbeiter') return json(MITARBEITER_OPTIONEN);
    if (pfad === '/hinweise') return json(hinweise);
    if (pfad === '/hinweise/zaehler') return json(hinweise.zaehler);
    if (pfad.startsWith('/notifications')) return json([]);
    if (pfad === '/zeiterfassung/server-zeit') {
      return json({
        server_utc: '2026-12-09T07:12:44Z',
        zeitzone: 'Europe/Berlin',
        lokale_zeit: '2026-12-09T08:12:44+01:00',
        wochentag: 'Mittwoch',
        sommerzeit: false,
        zeitzonen_kuerzel: 'MEZ',
        jahreszeit_label: 'Winterzeit (MEZ, UTC+1)',
        utc_offset_minuten: 60,
        zeitquelle_modus: 'system_ntp',
        zeitserver: 'ptbtime1.ptb.de',
        abgleich_ok: true,
      });
    }
    if (pfad === '/zeiterfassung/history') return json(HISTORIE);
    if (pfad.startsWith('/zeiterfassung')) return json([]);
    if (pfad.startsWith('/audit')) return json({ eintraege: [], chain: [] });
    return json([]);
  });
}
