/**
 * Seiten-Rest und API-Stub fuer den Wave-11-Visual-Proof: Forensik-Zeitachse
 * (/audit) und Wunschbericht-Builder (/auswertung).
 *
 * Die Fachdaten stehen in wave11-forensik-fixture.ts und
 * wave11-wunschbericht-fixture.ts. Hier bekommmt der Rest der Seite (Layout,
 * /audit-Umfeld, /auswertung-Umfeld, Mitarbeiterliste) gueltige
 * Minimal-Antworten, damit beim Laden nichts fehlschlaegt. Alle Daten sind
 * erfunden (Demo-Namen, E-Mails nur *@demo.local).
 */
import type { Page } from '@playwright/test';
import { FORENSIK, TENANT, USER, MIT_ARBEITER_IDS } from './wave11-forensik-fixture';
import { KATALOG, wunschberichtAntwort, type SpecEingang } from './wave11-wunschbericht-fixture';

/** Mandanten-Admin: passt in den /audit-Rollenguard und sieht den Wunschbericht-Tab. */
export const ADMIN_USER = {
  id: USER,
  email: 'admin@demo.local',
  vorname: 'Rita',
  nachname: 'Sachbearbeitung',
  rolle: 'admin',
  tenant_id: TENANT,
  erfasst_eigene_zeit: false,
};

const KETTEN_EINTRAG = (nr: number, aktion: string, typ: string): Record<string, unknown> => ({
  id: `c0000000-0000-4000-8000-${String(nr).padStart(12, '0')}`,
  tenant_id: TENANT,
  sequence_number: 4821 - nr,
  aktion,
  entitaet_typ: typ,
  entitaet_id: `e${String(nr).padStart(4, '0')}-aaaa-bbbb-cccc-ddddeeeeffff`,
  user_id: USER,
  user_name: 'Rita Sachbearbeitung',
  timestamp: `2026-12-1${nr % 6}T09:${String(nr * 7 % 60).padStart(2, '0')}:00+01:00`,
  previous_hash: 'a'.repeat(64),
  current_hash: 'b'.repeat(64),
  block_type: 'entry',
  neuer_wert: null,
});

function mitarbeiter(id: string, name: string, personalnummer: string, rolle: string): Record<string, unknown> {
  return {
    id,
    email: `${name.toLowerCase().replace(' ', '.')}@demo.local`,
    name,
    personalnummer,
    rolle,
    erfasst_eigene_zeit: rolle !== 'admin',
  };
}

const SEITEN_DATEN: Record<string, unknown> = {
  // Layout & Header (wie scripts/visual-proof-bmf.mjs)
  '/settings/arbzg': { arbzg_zeitzone: 'Europe/Berlin' },
  '/settings/clock-drift': { clock_drift_warn_sec: 120, clock_drift_block_sec: 600 },
  '/settings/mindestlohn': { mindestlohn_eur: '13.90', wirksam_eur: '12.82', quelle: 'mandant' },
  '/settings/mfa-policy': { mfa_pflicht_aktiv: false, mfa_pflicht_alle_rollen: false, mfa_pflicht_rollen: [] },
  '/auth/mfa/status': { pflicht: false, enabled: false, pflicht_rollen: [], has_passkey: false, passkey_anzahl: 0 },
  '/auth/passkeys': [],
  '/settings/aussendienst': { aussendienst_pro_aktiv: false, presets: [] },
  '/settings/gps': { gps_addon_aktiv: false, gps_modus: 'optional', gps_default_radius_green_m: 100, gps_default_radius_yellow_m: 300, gps_max_accuracy_m: 150, gps_retention_days: 90, gps_sichtbar_admin: true, gps_sichtbar_zentral_hr: true, gps_sichtbar_abteilungsleiter: true, gps_sichtbar_mitarbeiter_eigene: true, updated_at: null },
  '/audit-history': { total: 0, items: [] },
  '/notifications/live-alerts': { worked_today_min: 0, alerts: [] },
  '/hinweise/zaehler': { warnung: 0, kritisch: 0 },
  '/branding': { theme_preset: 'bau_orange', brand_accent_hex: null, brand_name_override: null, ui_variant: 'werkbank_klar', updated_at: null },
  '/auth/demo-status': { demo_mode: false, reset_interval: '60 Min. (private Sandbox)', sandbox_active: false, sandbox_slug: null, sandbox_expires_at: null, sandbox_ttl_sec: null },
  '/planung/einstellungen': { horizont_tage: 28, kolonne_id: null },
  '/gps/policy': { gps_addon_aktiv: false, gps_modus: 'aus', effective_enabled: false, default_radius_green_m: 50, default_radius_yellow_m: 150, max_accuracy_m: 100, can_view_own_map: true, can_view_team_map: false },
  '/branchen/einstellungen': {
    preset: 'bau_handwerk', preset_name: 'Bau & Handwerk',
    flags: { kolonnen: true, maschinen: true, gaeb: true, schichtplan: true, stempeluhr: true, stundenzettel: true, kiosk: true, zertifikate: true, auftragsbuchung: true },
    ueberschrieben: {}, auswahl_offen: false, preset_gewaehlt_am: '2026-11-02T09:00:00+01:00', pflichtregeln: [],
  },
  '/kalender/mitarbeiter': [
    { id: USER, label: 'Rita Sachbearbeitung', rolle: 'admin' },
    { id: MIT_ARBEITER_IDS.petra, label: 'Petra Baumann', rolle: 'mitarbeiter' },
  ],
  // GET /mitarbeiter?include_inactive=true: Mitarbeiterfilter der Forensik, auch fuer pruefer_readonly lesbar
  '/mitarbeiter': [
    mitarbeiter(USER, 'Rita Sachbearbeitung', '1001', 'admin'),
    mitarbeiter(MIT_ARBEITER_IDS.petra, 'Petra Baumann', '1044', 'kolonnenfuehrer'),
    mitarbeiter(MIT_ARBEITER_IDS.tomas, 'Tomas Demmwald', '1087', 'mitarbeiter'),
    mitarbeiter(MIT_ARBEITER_IDS.ivo, 'Ivo Kessler', '1092', 'mitarbeiter'),
    mitarbeiter(MIT_ARBEITER_IDS.marta, 'Marta Roth', '1110', 'mitarbeiter'),
    mitarbeiter('aaa0ba05-0000-4000-8000-000000000005', 'Nora Blank', '1102', 'mitarbeiter'),
  ],

  // /audit-Umfeld
  '/audit/health': { total_entries: 4821, valid_entries: 4821, invalid_entries: 0, integrity_percentage: 100.0 },
  '/audit/verify-integrity': { tenant_id: TENANT, total_entries: 4821, valid_entries: 4821, invalid_entries: 0, integrity_percentage: 100.0, first_tampered_entry: null, check_timestamp: '2026-12-16T05:30:00+00:00', entries: [] },
  '/audit/chain': [KETTEN_EINTRAG(1, 'create', 'zeiteintrag'), KETTEN_EINTRAG(2, 'update', 'korrektur'), KETTEN_EINTRAG(3, 'storno', 'zeiteintrag')],
  '/audit/suche': {
    gesamt: 2,
    von: '2026-11-16',
    bis: '2026-12-16',
    items: [
      { quelle: 'audit_change_history', id: 'a0000001-0000-4000-8000-000000000001', sequence_number: 4811, zeitpunkt: '2026-12-12T11:03:21+01:00', entitaet_typ: 'korrektur', entitaet_id: 'f1000004-0000-4000-8000-000000000004', aktion: 'update', user_id: USER, user_name: 'Rita Sachbearbeitung', grund: 'Pause nachgetragen', alt_wert: { pause: '00:00' }, neuer_wert: { pause: '00:30' }, changed_fields: ['pause'] },
      { quelle: 'zeitbuchung', id: 'a0000002-0000-4000-8000-000000000002', sequence_number: 4792, zeitpunkt: '2026-12-03T14:40:10+01:00', entitaet_typ: 'zeiteintrag', entitaet_id: 'f1000005-0000-4000-8000-000000000005', aktion: 'update', user_id: USER, user_name: 'Rita Sachbearbeitung', grund: 'Korrektur nach Abschluss', alt_wert: { timestamp: '17:02' }, neuer_wert: { timestamp: '16:32' }, changed_fields: ['timestamp'] },
    ],
  },
  '/audit/verfahrensdokumentation': {
    dokument_typ: 'GoBD-Verfahrensdokumentation',
    generiert_am_utc: '2026-12-16T05:30:00+00:00',
    keine_rechtsberatung: 'Diese Dokumentation beschreibt Verfahren, keine Rechtsberatung.',
    mandant: { id: TENANT, name: 'Beispielbau Demo GmbH', slug: 'beispielbau-demo', branche_preset: 'bau_handwerk', aktive_mitarbeiter_nach_rolle: { admin: 1, mitarbeiter: 6, kolonnenführer: 1, pruefer_readonly: 1 } },
    revisionssicherheit_gobd: {
      prinzip: 'Append-only Audit-Log mit Hash-Kette (GoBD/HGB §257)',
      hash_kette: 'SHA-256 über jeden Eintrag inkl. Vorgänger-Hash',
      export_formate: ['csv', 'xlsx', 'pdf'],
      audit_integritaet_live: { status: 'ok', total_entries: 4821, valid_entries: 4821, invalid_entries: 0, integrity_percentage: 100.0 },
      korrektur_frist_tage: 14,
    },
    arbeitszeit_und_compliance: {
      arbzg_auswertungszeitzone: 'Europe/Berlin',
      beginntag_prinzip: 'Kalendertag Ortszeit',
      rundungsregel: 'Handelsminuten (HH:MM)',
      pausen_automatik: { aktiv: true, dauer_minuten: 30, platzierung: 'mitte', rechtsprechung_hinweis: 'BAG: ab 6 h Arbeit Pausenpflicht.' },
    },
    offene_klaerungspunkte: ['Pausen-Platzierung mit Steuerberatung abstimmen.'],
    open_source_mitarbeit: { projekt_url: 'https://github.com/example/timestamps-demo', hinweis: 'Mitwirkung im Rahmen der Arbeitszeit nach Freigabe.' },
  },
  '/audit/bereich/auswertung': { bereich: 'auswertung', titel: 'Auswertung', nur_eigene: false, gesamt: 0, items: [] },

  // /auswertung-Umfeld (Seite laedt uebersicht + Zeitkarte, bevor der Tab wechselt)
  '/analytics/uebersicht': {
    zeitraum: { typ: 'monat', label: 'Dezember 2026', von: '2026-12-01', bis: '2026-12-31' },
    kennzahlen: [],
    gesamt_mitarbeiter: 0,
    serie: [],
    hinweise: [],
    limit: 100,
    offset: 0,
    summe: { soll_stunden: 0, ist_stunden: 0, saldo_stunden: 0, kumulativ_saldo_stunden: 0, urlaub_stunden: 0, krank_stunden: 0, nacht_stunden: 0, sonntag_stunden: 0, feiertag_stunden: 0, pausen_verstoesse: 0, tages_verstoesse: 0, ruhezeit_verstoesse: 0, mitarbeiter: 0, compliance_status: 'keine_daten' },
  },
  '/analytics/zeitkarte': {
    zeitraum: { typ: 'monat', label: 'Dezember 2026', von: '2026-12-01', bis: '2026-12-31' },
    mitarbeiter: { user_id: USER, name: 'Rita Sachbearbeitung', personalnummer: '1001', kolonne_name: null, rolle: 'admin' },
    auswaehlbare_mitarbeiter: [
      { user_id: USER, name: 'Rita Sachbearbeitung', personalnummer: '1001' },
      { user_id: MIT_ARBEITER_IDS.petra, name: 'Petra Baumann', personalnummer: '1044' },
    ],
    tage: [
      { datum: '2026-12-14', wochentag: 'Montag', ist_wochenende: false, ist_feiertag: false, feiertag_name: null, kommen: '07:12', gehen: '16:36', pause_minuten: 30, soll_stunden: 8, ist_stunden: 8.25, saldo_stunden: 0.25, nacht_stunden: 0, sonntag_stunden: 0, feiertag_stunden: 0, status_typ: 'arbeit', status_kuerzel: 'A', status_label: 'Arbeit', lohn_wertung: 'Arbeitszeit (gestempelt)', hinweise: [] },
      { datum: '2026-12-15', wochentag: 'Dienstag', ist_wochenende: false, ist_feiertag: false, feiertag_name: null, kommen: '07:05', gehen: '15:35', pause_minuten: 30, soll_stunden: 8, ist_stunden: 8, saldo_stunden: 0, nacht_stunden: 0, sonntag_stunden: 0, feiertag_stunden: 0, status_typ: 'arbeit', status_kuerzel: 'A', status_label: 'Arbeit', lohn_wertung: 'Arbeitszeit (gestempelt)', hinweise: [] },
    ],
    konten: [],
    retro_deltas: [],
    zusammenfassung: { soll_stunden: 16, ist_stunden: 16.25, saldo_stunden: 0.25, kumulativ_saldo_stunden: 0.25, pausen_minuten: 60, pausen_stunden: 1, zuschlaege_gesamt_stunden: 0, nacht_stunden: 0, sonntag_stunden: 0, feiertag_stunden: 0, urlaub_tage: 0, urlaub_stunden: 0, krank_mit_lfz_tage: 0, krank_mit_lfz_stunden: 0, krank_ohne_lfz_tage: 0, krank_ohne_lfz_stunden: 0, ueberstundenabbau_tage: 0, ueberstundenabbau_stunden: 0, sonstige_fehlzeit_tage: 0, sonstige_fehlzeit_stunden: 0, arbeitstage_anzahl: 2, compliance_status: 'gruen', lohnbuero_hinweis: '' },
  },
};

export interface Antworten {
  user?: typeof ADMIN_USER;
  forensik?: typeof FORENSIK;
  /** Soviele Forensik-Aufrufe scheitern nacheinander (HTTP 500), bevor Daten kommen */
  forensikAusfaelle?: number;
  /** Soviele Katalog-Aufrufe scheitern nacheinander (HTTP 500), bevor der Katalog kommt */
  katalogAusfaelle?: number;
  /** Jede Auswertung scheitert mit dieser Meldung (HTTP 400, wie das Backend sie meldet) */
  auswertungFehler?: string;
}

/** Ein aufgezeichneter API-Aufruf; `query` sind die URL-Parameter, `daten` der JSON-Koerper */
export interface Anfrage {
  pfad: string;
  methode: string;
  query: Record<string, string>;
  daten?: unknown;
}

/**
 * API-Stub fuer alle /api/v1-Aufrufe und Aufzeichnung jeder Anfrage (in
 * Reihenfolge des Eintreffens). Unbekannte Pfade bekommen eine leere
 * Antwort, damit die App nicht in einen Fehler laeuft.
 */
export async function api(page: Page, varianten: Antworten = {}): Promise<Anfrage[]> {
  const user = varianten.user ?? ADMIN_USER;
  const forensik = varianten.forensik ?? FORENSIK;
  let forensikAusfaelle = varianten.forensikAusfaelle ?? 0;
  let katalogAusfaelle = varianten.katalogAusfaelle ?? 0;
  const anfragen: Anfrage[] = [];

  await page.route('**/api/v1/**', (route) => {
    const anfrage = route.request();
    const url = new URL(anfrage.url());
    const pfad = url.pathname.replace('/api/v1', '');
    const methode = anfrage.method();
    const koerper = anfrage.postData();
    const daten = koerper ? JSON.parse(koerper) : undefined;
    anfragen.push({ pfad, methode, query: Object.fromEntries(url.searchParams), daten });
    const json = (antwort: unknown, status = 200) =>
      route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(antwort) });

    if (pfad === '/auth/me') return json(user);
    if (pfad === '/audit/forensik') {
      if (forensikAusfaelle > 0) {
        forensikAusfaelle -= 1;
        return json({ detail: 'Datenbank nicht erreichbar' }, 500);
      }
      return json(forensik);
    }
    if (pfad === '/analytics/wunschbericht/spalten') {
      if (katalogAusfaelle > 0) {
        katalogAusfaelle -= 1;
        return json({ detail: 'Spaltenkatalog nicht erreichbar' }, 500);
      }
      return json(KATALOG);
    }
    if (pfad === '/analytics/wunschbericht' && methode === 'POST') {
      if (varianten.auswertungFehler) return json({ detail: varianten.auswertungFehler }, 400);
      return json(wunschberichtAntwort(daten as SpecEingang));
    }
    if (pfad === '/analytics/wunschbericht/export' && methode === 'POST') {
      // Export wie _download(): CSV-Anhang
      return route.fulfill({
        status: 200,
        contentType: 'text/csv; charset=utf-8',
        headers: { 'content-disposition': 'attachment; filename="TimeStamps_Wunschbericht.csv"' },
        body: 'Mitarbeiter;Anzahl;Summe Stunden\r\n',
      });
    }
    if (pfad in SEITEN_DATEN) return json(SEITEN_DATEN[pfad]);
    return json([]);
  });
  return anfragen;
}
