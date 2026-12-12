/**
 * Fixtures fuer den MS-13-Visual-Proof: Mandant, Modulflags, Stundenzettel,
 * Hinweise, Zertifikate und der API-Stub (route.fulfill) fuer alle neuen Routen.
 */
import type { Page } from '@playwright/test';

const TENANT = '11111111-1111-1111-1111-111111111111';
const USER = '12345678-1234-1234-1234-123456789013';
const AUFTRAG = '22222222-2222-2222-2222-222222222222';
const BOGEN = '33333333-3333-3333-3333-333333333333';

const ADMIN_USER = {
  id: USER,
  email: 'admin@demo.local',
  vorname: 'Rita',
  nachname: 'Sachbearbeitung',
  rolle: 'admin',
  tenant_id: TENANT,
  erfasst_eigene_zeit: true,
};

/** Kolonnenfuehrer mit Stempel-Konto: die MS11-Trennung sperrt Backoffice
 * vom Stempelbereich aus, Kolonnenfuehrer stempeln aber — nur so sind
 * Stundenzettel-Matrix UND Freigabe-Inbox gleichzeitig sichtbar. */
export const STAMPEL_USER = { ...ADMIN_USER, rolle: 'kolonnenführer' as const };

const MODULE = [
  ['kolonnen', 'Kolonnen', 'Stammkolonnen und deren Einsatz planen und buchen.'],
  ['maschinen', 'Maschinen', 'Maschineneinsatz (vorbereitet, noch ohne eigenen Bereich).'],
  ['gaeb', 'GAEB', 'GAEB-Kennzeichnung auf den Leistungspositionen der Aufträge.'],
  ['schichtplan', 'Schichtplan', 'Schichtmodelle, Zyklen und Schichtzuordnungen.'],
  ['stempeluhr', 'Stempeluhr', 'Live-Zeiterfassung über Kommen/Gehen und Pausen.'],
  ['stundenzettel', 'Stundenzettel', 'Wochenbogen Auftrag × Tag für Büro- und Vertrauensarbeitszeit.'],
  ['kiosk', 'Kiosk', 'Gemeinsames Terminal zum Stempeln mit PIN oder Badge.'],
  ['zertifikate', 'Zertifikate', 'Nachweise der Mitarbeiter mit Ablaufdatum.'],
  ['auftragsbuchung', 'Auftragsbuchung', 'Buchung von Stunden und Leistungen direkt auf Aufträge.'],
].map(([id, label, beschreibung]) => ({ id, label, beschreibung }));

const FLAGS_BAu = {
  kolonnen: true, maschinen: true, gaeb: true, schichtplan: true, stempeluhr: true,
  stundenzettel: false, kiosk: false, zertifikate: true, auftragsbuchung: true,
};
const FLAGS_BUERO = {
  kolonnen: false, maschinen: false, gaeb: false, schichtplan: false, stempeluhr: false,
  stundenzettel: true, kiosk: false, zertifikate: false, auftragsbuchung: true,
};

const PRESETS = [
  { id: 'bau_handwerk', name: 'Bau & Handwerk', beschreibung: 'Kolonnen, Maschinen, GAEB und Schichtplan: der volle Umfang für Baustellen und Handwerksbetriebe.', flags: FLAGS_BAu },
  { id: 'buero_agentur', name: 'Büro & Agentur', beschreibung: 'Stundenzettel und Auftragsbuchung ohne Stempeluhr - für Büro- und Agenturteams.', flags: FLAGS_BUERO },
  { id: 'einzelbetrieb', name: 'Einzelbetrieb', beschreibung: 'Stempeluhr und Stundenzettel in einer Person, ohne Kolonnen und Schichtplan.', flags: FLAGS_BUERO },
  { id: 'industrie_schicht', name: 'Industrie & Schichtbetrieb', beschreibung: 'Schichtplan und Kiosk-Terminal für Schichtbetriebe, ohne Stundenzettel.', flags: FLAGS_BAu },
  { id: 'gastro_pflege', name: 'Gastro & Pflege', beschreibung: 'Schichtplan und Kiosk-Terminal für Gastronomie und Pflege, ohne Auftragsbuchung.', flags: FLAGS_BAu },
];

// Fuer die Screenshots sind alle Module sichtbar; die Ueberschreibungen
// zeigen, wie ein einzelnes Modul vom Preset abweicht.
const FLAGS_ANSICHT = { ...FLAGS_BUERO, kiosk: true, zertifikate: true };

const EINSTELLUNGEN = {
  preset: 'buero_agentur',
  preset_name: 'Büro & Agentur',
  flags: FLAGS_ANSICHT,
  ueberschrieben: { kiosk: true, zertifikate: true },
  auswahl_offen: false,
  preset_gewaehlt_am: '2026-12-01T09:00:00+01:00',
};

export const EINSTELLUNGEN_OFFEN = { ...EINSTELLUNGEN, auswahl_offen: true, preset_gewaehlt_am: null };

const AUFTRAEGE = [
  { id: AUFTRAG, tenant_id: TENANT, name: 'Neubau Musterweg', nummer: 'A-1042', kunde: 'Muster GmbH', status: 'aktiv', is_active: true, created_at: '', updated_at: '' },
  { id: '22222222-2222-2222-2222-222222222223', tenant_id: TENANT, name: 'Sanierung Rathaus', nummer: 'A-1043', kunde: 'Stadt Musterstadt', status: 'aktiv', is_active: true, created_at: '', updated_at: '' },
];

const KOPF = {
  id: BOGEN,
  user_id: USER,
  user_name: 'Rita Sachbearbeitung',
  kw_start: '2026-12-07',
  status: 'entwurf',
  gesamt_stunden: '38.50',
  notiz: null,
  abgegeben_am: null,
  abgegeben_von_name: null,
  freigegeben_am: null,
  freigegeben_von_name: null,
  freigegeben_notiz: null,
  zurueckgegeben_am: null,
  zurueckgegeben_von_name: null,
  zurueckgabe_grund: null,
  storniert_am: null,
  storniert_von_name: null,
  storno_grund: null,
  erstellt_am: '2026-12-07T08:00:00+01:00',
  aktualisiert_am: '2026-12-08T16:00:00+01:00',
};

const DETAIL = {
  ...KOPF,
  positionen: [
    { id: 'p1', auftrag_id: AUFTRAG, auftrag_nummer: 'A-1042', auftrag_name: 'Neubau Musterweg', wochentag: 0, stunden: '8.00', notiz: null },
    { id: 'p2', auftrag_id: AUFTRAG, auftrag_nummer: 'A-1042', auftrag_name: 'Neubau Musterweg', wochentag: 1, stunden: '7.50', notiz: null },
    { id: 'p3', auftrag_id: AUFTRAG, auftrag_nummer: 'A-1042', auftrag_name: 'Neubau Musterweg', wochentag: 2, stunden: '8.00', notiz: null },
    { id: 'p4', auftrag_id: AUFTRAG, auftrag_nummer: 'A-1042', auftrag_name: 'Neubau Musterweg', wochentag: 3, stunden: '7.00', notiz: null },
    { id: 'p5', auftrag_id: AUFTRAG, auftrag_nummer: 'A-1042', auftrag_name: 'Neubau Musterweg', wochentag: 4, stunden: '8.00', notiz: null },
  ],
  tages_summen: ['8.00', '7.50', '8.00', '7.00', '8.00', '0.00', '0.00'],
  auftrag_summen: [{ auftrag_id: AUFTRAG, stunden: '38.50' }],
};

const INBOX = [
  { ...KOPF, id: '44444444-4444-4444-4444-444444444444', user_id: '55555555-5555-5555-5555-555555555555', user_name: 'Max Beispiel', status: 'abgegeben', gesamt_stunden: '40.00', abgegeben_am: '2026-12-08T17:10:00+01:00' },
];

const REGELN = {
  ausstempelung_stunden: 12,
  antrag_stunden: 48,
  zertifikat_tage: 30,
  budget_warnung_prozent: 80,
  budget_kritisch_prozent: 100,
  ampel_gelb_stunden: 20,
  ampel_rot_stunden: 40,
};

export const HINWEISE = {
  hinweise: [
    { schluessel: 'vergessene_ausstempelung:kritisch:e1', regel: 'vergessene_ausstempelung', schwere: 'kritisch', titel: 'Vergessene Ausstempelung', text: 'Max Beispiel hat bis jetzt nicht gegangen: offen seit 26,0 Stunden (Stempel vom 07.12.2026 um 06:00 Uhr).', entitaet_typ: 'zeiteintrag', entitaet_id: '66666666-6666-6666-6666-666666666666', user_id: '55555555-5555-5555-5555-555555555555', user_name: 'Max Beispiel', datum: '2026-12-07' },
    { schluessel: 'auftragsbudget:warnung:a1', regel: 'auftragsbudget', schwere: 'warnung', titel: 'Auftragsbudget fast erreicht', text: 'Auftrag A-1042 Neubau Musterweg: 84,0 von 100,00 Stunden gebucht (84,0 %).', entitaet_typ: 'auftrag', entitaet_id: AUFTRAG, user_id: null, user_name: null, datum: null },
    { schluessel: 'zertifikat:kritisch:z1', regel: 'zertifikat', schwere: 'kritisch', titel: 'Zertifikat abgelaufen', text: 'Kranprüfung (TÜV-Nachweis) von Erika Muster ist am 01.12.2026 abgelaufen.', entitaet_typ: 'mitarbeiter_zertifikat', entitaet_id: '77777777-7777-7777-7777-777777777777', user_id: USER, user_name: 'Erika Muster', datum: '2026-12-01' },
  ],
  zaehler: { warnung: 1, kritisch: 2 },
  regeln: REGELN,
  zeitpunkt: '2026-12-08T12:00:00+01:00',
};

const ZERTIFIKATE = [
  { id: 'z1', mitarbeiter_id: USER, mitarbeiter_vorname: 'Erika', mitarbeiter_nachname: 'Muster', typ: 'tuev', bezeichnung: 'Kranprüfung', ausgestellt_am: '2025-12-01', gueltig_bis: '2026-12-01', notiz: null, is_active: true, status: 'abgelaufen', tage_bis_ablauf: -7 },
  { id: 'z2', mitarbeiter_id: USER, mitarbeiter_vorname: 'Erika', mitarbeiter_nachname: 'Muster', typ: 'uvv', bezeichnung: 'Leiterprüfung', ausgestellt_am: '2026-01-10', gueltig_bis: '2027-01-05', notiz: null, is_active: true, status: 'laeuft_ab', tage_bis_ablauf: 28 },
  { id: 'z3', mitarbeiter_id: USER, mitarbeiter_vorname: 'Erika', mitarbeiter_nachname: 'Muster', typ: 'ersthelfer', bezeichnung: 'Erste-Hilfe-Kurs', ausgestellt_am: '2025-06-01', gueltig_bis: null, notiz: null, is_active: true, status: 'gueltig', tage_bis_ablauf: null },
];

const KIOSK_STATUS = {
  mitarbeiter: { id: USER, vorname: 'Rita', nachname: 'Sachbearbeitung' },
  offene_schicht: { kommen_am: '2026-12-08T07:02:00+01:00' },
  laufende_pause: null,
  letzter_stempel: { typ: 'kommen', timestamp: '2026-12-08T07:02:00+01:00', auftrag_name: 'Neubau Musterweg' },
  naechster_schritt: 'pause_start',
  erlaubte_schritte: ['pause_start', 'gehen'],
};

const KIOSK_VERWALTUNG = {
  zugaenge: [
    { mitarbeiter_id: USER, vorname: 'Rita', nachname: 'Sachbearbeitung', pin_gesetzt: true, badge_ausgestellt_am: '2026-12-01T10:00:00+01:00', is_gesperrt: false, letzte_anmeldung: '2026-12-08T07:02:00+01:00' },
    { mitarbeiter_id: '55555555-5555-5555-5555-555555555555', vorname: 'Max', nachname: 'Beispiel', pin_gesetzt: false, badge_ausgestellt_am: null, is_gesperrt: true, letzte_anmeldung: null },
  ],
  login_sperre: { fehlversuche: 3, gesperrt_bis: null },
};

export type Antworten = {
  einstellungen?: typeof EINSTELLUNGEN;
  hinweise?: typeof HINWEISE;
  zertifikate?: typeof ZERTIFIKATE;
  stundenzettel?: unknown[];
  detailStatus?: string;
  abgabeStatus?: number;
  kioskSessionStatus?: number;
  user?: typeof ADMIN_USER | typeof STAMPEL_USER;
};

export async function api(page: Page, varianten: Antworten = {}): Promise<void> {
  const einstellungen = varianten.einstellungen ?? EINSTELLUNGEN;
  // Wer eingeloggt ist, entscheidet der Test — /auth/me darf den
  // localStorage-User nicht hartcodiert ueberschreiben.
  const user = varianten.user ?? ADMIN_USER;
  const hinweise = varianten.hinweise ?? HINWEISE;
  const zertifikate = varianten.zertifikate ?? ZERTIFIKATE;
  const boegen = varianten.stundenzettel ?? [KOPF];
  const detail = { ...DETAIL, status: varianten.detailStatus ?? DETAIL.status };

  await page.route('**/api/v1/**', async (route) => {
    const anfrage = route.request();
    const pfad = new URL(anfrage.url()).pathname.replace('/api/v1', '');
    const methode = anfrage.method();
    const json = (daten: unknown, status = 200) =>
      route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(daten) });

    // --- Kiosk (tokenlos) ---
    if (pfad === '/kiosk/session' && methode === 'POST') {
      if (varianten.kioskSessionStatus === 429) {
        return json({ detail: { message: 'Zu viele Fehlversuche. Bitte 60 Sekunden warten.' } }, 429);
      }
      return json({ token: 'kiosk-token', expires_in: 300, mitarbeiter: { id: USER, vorname: 'Rita', nachname: 'Sachbearbeitung' } });
    }
    if (pfad === '/kiosk/status') return json(KIOSK_STATUS);
    if (pfad === '/kiosk/auftraege') {
      return json(AUFTRAEGE.map((a) => ({ id: a.id, nummer: a.nummer, name: a.name })));
    }
    if (pfad === '/kiosk/stempeln') {
      return json({
        id: 'e9', typ: 'pause_start', timestamp: '2026-12-08T12:00:00+01:00',
        timestamp_gerundet: '2026-12-08T12:00:00+01:00', auftrag_id: null,
        pause_ergaenzt: null, pausen_ergaenzt: [], warnungen: [],
      });
    }

    if (pfad === '/auth/me') return json(user);
    if (pfad === '/branchen/einstellungen') return json(einstellungen);
    if (pfad === '/branchen/presets') return json({ presets: PRESETS, module: MODULE });
    if (pfad === '/auftraege') return json(AUFTRAEGE);
    if (pfad === '/stundenzettel/' || pfad === '/stundenzettel') return json(boegen);
    if (pfad === '/stundenzettel/inbox') return json(INBOX);
    if (pfad === '/stundenzettel/kundennachweis') return json({}, 404);
    if (pfad === `/stundenzettel/${BOGEN}`) return json(detail);
    if (pfad === `/stundenzettel/${BOGEN}/abgeben` && methode === 'POST') {
      return json(
        {
          detail: {
            message: 'An Tagen mit Stempeln dürfen keine Stunden im Stundenzettel stehen.',
            stempel_tage: ['2026-12-08'],
          },
        },
        varianten.abgabeStatus ?? 409,
      );
    }
    if (pfad === '/hinweise') return json(hinweise);
    if (pfad === '/hinweise/zaehler') return json(hinweise.zaehler);
    if (pfad === '/hinweise/einstellungen') return json({ regeln: REGELN });
    if (pfad === '/zertifikate') return json(zertifikate);
    if (pfad === '/kalender/mitarbeiter') {
      return json([{ id: USER, name: 'Rita Sachbearbeitung' }, { id: '55555555-5555-5555-5555-555555555555', name: 'Max Beispiel' }]);
    }
    if (pfad === '/kiosk/verwaltung') return json(KIOSK_VERWALTUNG);
    if (pfad === '/pausen-automatik/einstellungen') {
      return json({ aktiv: true, dauer_minuten: 30, platzierung: 'mitte', feste_uhrzeit: '12:30' });
    }
    if (pfad === '/pausen-automatik/vorschau' || pfad === '/pausen-automatik/ausfuehren') {
      return json({
        gepruefte_tage: 2,
        ergaenzt: [
          { user_id: USER, user_name: 'Rita Sachbearbeitung', tag: '2026-12-08', pause_start: '2026-12-08T11:45:00+01:00', pause_ende: '2026-12-08T12:15:00+01:00', dauer_minuten: 30, nach_sechs_stunden: false },
        ],
        uebersprungen: [
          { user_id: '55555555-5555-5555-5555-555555555555', user_name: 'Max Beispiel', tag: '2026-12-08', grund: 'Es fehlen weniger als 15 Minuten - das ist kein dokumentierbarer Pausenblock.' },
        ],
      });
    }

    if (methode !== 'GET') return json({}, 200);
    return json({}, 200);
  });
}


export { AUFTRAG, BOGEN, TENANT, USER, ADMIN_USER };
