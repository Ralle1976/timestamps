/**
 * Forensik-Antwort fuer den Wave-11-Visual-Proof (GET /api/v1/audit/forensik).
 *
 * Alle Daten sind erfunden (Demo-Namen), in Form aber identisch mit den echten
 * Antworten aus backend/app/services/forensik_*.py: Titel, Details-Schluessel
 * und Anomalie-Texte folgen den dortigen Mustern, Zeitstempel stehen wie
 * geliefert in UTC, neuestes Ereignis zuerst. Alle 11 Ereignistypen und alle
 * 8 Anomalie-Arten kommen vor.
 */

export const TENANT = '87654321-4321-4321-4321-210987654321';
export const USER = '12345678-1234-1234-1234-123456789013';

/** Mitarbeiter-Ids, wie sie Forensik-Ereignisse und /mitarbeiter gemeinsam tragen */
export const MIT_ARBEITER_IDS = {
  petra: 'aaa0ba01-0000-4000-8000-000000000001',
  tomas: 'aaa0ba02-0000-4000-8000-000000000002',
  ivo: 'aaa0ba03-0000-4000-8000-000000000003',
  marta: 'aaa0ba04-0000-4000-8000-000000000004',
} as const;

const { petra: PETRA, tomas: TOMAS, ivo: IVO, marta: MARTA } = MIT_ARBEITER_IDS;
const SAM = '12345678-1234-1234-1234-123456789017';

export interface ForensikEreignisFixture {
  id: string;
  typ: string;
  zeitpunkt: string;
  titel: string;
  mitarbeiter_id: string | null;
  mitarbeiter_name: string | null;
  akteur_id: string | null;
  akteur_name: string | null;
  wirksam_ab: string | null;
  details: Record<string, string>;
  anomalien: Array<{ code: string; grad: string; text: string }>;
}

/** Schwellen wie backend/app/services/forensik_regeln.py, drift_sec ist der Mandantenwert */
export const FORENSIK_SCHWELLEN = {
  rueckwirkend_tage: 31,
  spaet_erfasst_stunden: 72,
  drift_standard_sec: 300,
  nachtstempel_von_stunde: 23,
  nachtstempel_bis_stunde: 4,
  haeufung_storno_anzahl: 3,
  haeufung_storno_minuten: 60,
  haeufung_korrekturen_anzahl: 5,
  drift_sec: 240,
};

const EREIGNISSE: ForensikEreignisFixture[] = [
  {
    id: `stempel:1000001-0000-4000-8000-000000000001`,
    typ: 'stempel',
    zeitpunkt: '2026-12-15T22:38:04Z',
    titel: 'Stempel Gehen',
    mitarbeiter_id: PETRA,
    mitarbeiter_name: 'Petra Baumann',
    akteur_id: PETRA,
    akteur_name: 'Petra Baumann',
    wirksam_ab: '2026-12-15',
    details: { Stempelart: 'Gehen', Stempelzeit: '23:38', Herkunft: 'Gestempelt', Drift: '+412 s' },
    anomalien: [
      { code: 'DRIFT_SPITZE', grad: 'mittel', text: 'Geraete-Uhr +412 Sekunden neben der Serverzeit (Schwelle 240 s).' },
      { code: 'NACHTSTEMPEL', grad: 'niedrig', text: 'Stempel um 23:38 Uhr (zwischen 23 und 4 Uhr).' },
    ],
  },
  {
    id: `entscheidung:1000002-0000-4000-8000-000000000002`,
    typ: 'entscheidung',
    zeitpunkt: '2026-12-13T07:20:00Z',
    titel: 'Korrekturantrag freigegeben: Zeitstempel',
    mitarbeiter_id: IVO,
    mitarbeiter_name: 'Ivo Kessler',
    akteur_id: IVO,
    akteur_name: 'Ivo Kessler',
    wirksam_ab: '2026-10-28',
    details: {
      Feld: 'Zeitstempel',
      Antrag: '12.12.2026 11:04',
      Entscheidung: 'freigegeben',
      Notiz: 'Mit dem Kolonnenführer abgesprochen',
    },
    anomalien: [
      { code: 'EIGENENTSCHEID', grad: 'hoch', text: 'Der eigene Korrekturantrag wurde selbst entschieden.' },
      {
        code: 'NACH_FESTSCHREIBUNG',
        grad: 'hoch',
        text: 'Wirksam ab 28.10.2026, der Monat wurde am 05.11.2026 09:12 festgeschrieben - danach erfasst.',
      },
    ],
  },
  {
    id: `korrektur:1000002-0000-4000-8000-000000000002`,
    typ: 'korrektur',
    zeitpunkt: '2026-12-12T10:04:10Z',
    titel: 'Korrekturantrag gestellt: Zeitstempel',
    mitarbeiter_id: IVO,
    mitarbeiter_name: 'Ivo Kessler',
    akteur_id: IVO,
    akteur_name: 'Ivo Kessler',
    wirksam_ab: '2026-10-28',
    details: { Feld: 'Zeitstempel', Alt: '16:25', Neu: '16:55', Grund: 'Pause nicht ausgekartet' },
    anomalien: [
      {
        code: 'NACH_FESTSCHREIBUNG',
        grad: 'hoch',
        text: 'Wirksam ab 28.10.2026, der Monat wurde am 05.11.2026 09:12 festgeschrieben - danach erfasst.',
      },
      { code: 'HAEUFUNG_KORREKTUREN', grad: 'mittel', text: '6 Korrekturantraege fuer diese Person im Dezember 2026.' },
    ],
  },
  {
    id: `stempel:1000003-0000-4000-8000-000000000003`,
    typ: 'stempel',
    zeitpunkt: '2026-12-12T10:03:21Z',
    titel: 'Stempel Gehen nachgetragen',
    mitarbeiter_id: IVO,
    mitarbeiter_name: 'Ivo Kessler',
    akteur_id: IVO,
    akteur_name: 'Ivo Kessler',
    wirksam_ab: '2026-12-09',
    details: { Stempelart: 'Gehen', Stempelzeit: '16:25', Herkunft: 'Manuell erfasst', Grund: 'Kiosk ausgefallen, Stempel vergessen' },
    anomalien: [
      { code: 'SPAET_ERFASST', grad: 'mittel', text: 'Stempelzeit 09.12.2026 16:25, erst 3 Tage spaeter erfasst.' },
    ],
  },
  {
    id: `storno:1000004-0000-4000-8000-000000000004`,
    typ: 'storno',
    zeitpunkt: '2026-12-10T08:12:44Z',
    titel: 'Stempel storniert (Kommen)',
    mitarbeiter_id: MARTA,
    mitarbeiter_name: 'Marta Roth',
    akteur_id: USER,
    akteur_name: 'Rita Sachbearbeitung',
    wirksam_ab: '2026-12-09',
    details: { Stempelart: 'Kommen', Stempelzeit: '06:58', Grund: 'Doppelstempel am Kiosk' },
    anomalien: [
      { code: 'HAEUFUNG_STORNO', grad: 'mittel', text: '4 Stornos desselben Akteurs innerhalb von 42 Minuten.' },
    ],
  },
  {
    id: `aenderung:1000005-0000-4000-8000-000000000005`,
    typ: 'satz',
    zeitpunkt: '2026-12-08T09:15:00Z',
    titel: 'Stundensatz geändert',
    mitarbeiter_id: IVO,
    mitarbeiter_name: 'Ivo Kessler',
    akteur_id: USER,
    akteur_name: 'Rita Sachbearbeitung',
    wirksam_ab: '2026-12-01',
    details: { Lohnsatz: '32,10 € → 34,00 €' },
    anomalien: [],
  },
  {
    id: `aenderung:1000006-0000-4000-8000-000000000006`,
    typ: 'zeitmodell',
    zeitpunkt: '2026-12-07T09:00:00Z',
    titel: 'Zeitmodell-Zuweisung geändert',
    mitarbeiter_id: MARTA,
    mitarbeiter_name: 'Marta Roth',
    akteur_id: USER,
    akteur_name: 'Rita Sachbearbeitung',
    wirksam_ab: '2026-11-02',
    details: { 'Gültig ab': '02.11.2026', Felder: 'wochenstunden, schicht', Grund: 'Wechsel in die Spätschicht' },
    anomalien: [
      {
        code: 'NACH_FESTSCHREIBUNG',
        grad: 'hoch',
        text: 'Wirksam ab 02.11.2026, der Monat wurde am 30.11.2026 17:00 festgeschrieben - danach erfasst.',
      },
      { code: 'RUECKWIRKEND', grad: 'mittel', text: 'Wirksam ab 02.11.2026, erst 35 Tage danach erfasst.' },
    ],
  },
  {
    id: `aenderung:1000007-0000-4000-8000-000000000007`,
    typ: 'stammdaten',
    zeitpunkt: '2026-12-05T12:24:00Z',
    titel: 'Mitarbeiterstammsatz geändert',
    mitarbeiter_id: TOMAS,
    mitarbeiter_name: 'Tomas Demmwald',
    akteur_id: USER,
    akteur_name: 'Rita Sachbearbeitung',
    wirksam_ab: null,
    details: { Felder: 'personalnummer', Grund: 'Vertipper in der Personalnummer' },
    anomalien: [],
  },
  {
    id: `vier_augen:1000008-0000-4000-8000-000000000008:entscheidung`,
    typ: 'vier_augen',
    zeitpunkt: '2026-12-04T15:47:00Z',
    titel: 'Vier-Augen-Freigabe freigegeben: Sammelstorno',
    mitarbeiter_id: PETRA,
    mitarbeiter_name: 'Petra Baumann',
    akteur_id: USER,
    akteur_name: 'Rita Sachbearbeitung',
    wirksam_ab: null,
    details: {
      Aktion: 'Sammelstorno',
      Ziel: 'tag: 28.11.2026, anzahl: 12',
      Grund: 'Feiertag falsch geplant',
      Status: 'freigegeben',
    },
    anomalien: [],
  },
  {
    id: `konto:1000009-0000-4000-8000-000000000009`,
    typ: 'konto',
    zeitpunkt: '2026-12-02T06:30:00Z',
    titel: 'Kontobewegung: Korrektur (Urlaubskonto)',
    mitarbeiter_id: IVO,
    mitarbeiter_name: 'Ivo Kessler',
    akteur_id: USER,
    akteur_name: 'Rita Sachbearbeitung',
    wirksam_ab: '2026-11-06',
    details: { Betrag: '-5,00', Periode: '11/2026', 'Gültig am': '06.11.2026', Grund: 'Urlaubstag ohne Antrag' },
    anomalien: [
      {
        code: 'NACH_FESTSCHREIBUNG',
        grad: 'hoch',
        text: 'Wirksam ab 06.11.2026, der Monat wurde am 30.11.2026 17:00 festgeschrieben - danach erfasst.',
      },
    ],
  },
  {
    id: `abschluss:1000010-0000-4000-8000-000000000010:festgeschrieben_am`,
    typ: 'abschluss',
    zeitpunkt: '2026-11-30T16:00:00Z',
    titel: 'Monatsabschluss festgeschrieben: November 2026',
    mitarbeiter_id: IVO,
    mitarbeiter_name: 'Ivo Kessler',
    akteur_id: USER,
    akteur_name: 'Rita Sachbearbeitung',
    wirksam_ab: null,
    details: { Monat: 'November 2026', Stufe: 'festgeschrieben', Kommentar: 'Lohnfreigabe erteilt' },
    anomalien: [],
  },
  {
    id: `aenderung:1000011-0000-4000-8000-000000000011`,
    typ: 'aenderung',
    zeitpunkt: '2026-11-28T10:11:00Z',
    titel: 'Planungseintrag geändert',
    mitarbeiter_id: PETRA,
    mitarbeiter_name: 'Petra Baumann',
    akteur_id: SAM,
    akteur_name: 'Sam Ohm',
    wirksam_ab: null,
    details: { Felder: 'kolonne_id, datum', Grund: 'Umverteilung auf Kolonne Süd' },
    anomalien: [],
  },
];

function zaehlen(schluessel: string[]): Record<string, number> {
  const anzahl: Record<string, number> = {};
  for (const name of schluessel) anzahl[name] = (anzahl[name] ?? 0) + 1;
  return anzahl;
}

export const FORENSIK = {
  von: '2026-11-16',
  bis: '2026-12-16',
  ereignisse: EREIGNISSE,
  gesamt: EREIGNISSE.length,
  limit_erreicht: false,
  anzahl_nach_typ: zaehlen(EREIGNISSE.map((ereignis) => ereignis.typ)),
  anzahl_nach_anomalie: zaehlen(EREIGNISSE.flatMap((ereignis) => ereignis.anomalien.map((fund) => fund.code))),
  schwellen: FORENSIK_SCHWELLEN,
};
