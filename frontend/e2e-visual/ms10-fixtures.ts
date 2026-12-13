/**
 * Fixtures fuer den MS10-Visual-Proof (Leitstand + Druck + Zweitmonitor).
 *
 * Erfundene, aber formgleiche API-Antworten (planungstafel_schemas.py).
 * Der Monitor-Payload enthaelt bewusst NUR die maskierten Felder — kein
 * Typ, kein Grund, keine Satz-/Lohnfelder (DSGVO-Whitelist).
 */

const TENANT = '87654321-4321-4321-4321-210987654321';

export const ADMIN_USER = {
  id: '12345678-1234-1234-1234-123456789013',
  email: 'admin@demo.local',
  vorname: 'Rita',
  nachname: 'Sachbearbeitung',
  rolle: 'admin',
  tenant_id: TENANT,
};

const AUFTRAG_NORD = 'aaaaaaaa-0000-4000-8000-000000000001';
const AUFTRAG_SUED = 'aaaaaaaa-0000-4000-8000-000000000002';
const AUFTRAG_HALLE = 'aaaaaaaa-0000-4000-8000-000000000003';
const MASCHINE_BAGGER = 'bbbbbbbb-0000-4000-8000-000000000001';
const MASCHINE_RADLADER = 'bbbbbbbb-0000-4000-8000-000000000002';
const KOLLONNE_A = 'cccccccc-0000-4000-8000-000000000001';
const KOLLONNE_B = 'cccccccc-0000-4000-8000-000000000002';
const QUALI_KRAN = 'dddddddd-0000-4000-8000-000000000001';
const QUALI_ELEKTRO = 'dddddddd-0000-4000-8000-000000000002';

const ANNA = 'eeeeeeee-0000-4000-8000-000000000001';
const BEN = 'eeeeeeee-0000-4000-8000-000000000002';
const CEM = 'eeeeeeee-0000-4000-8000-000000000003';
const DANA = 'eeeeeeee-0000-4000-8000-000000000004';
const EMIL = 'eeeeeeee-0000-4000-8000-000000000005';
const FRIDA = 'eeeeeeee-0000-4000-8000-000000000006';

interface Einsatz {
  id: string;
  datum: string;
  slot: 'tag' | 'frueh' | 'spaet' | 'nacht';
  start_zeit: string | null;
  end_zeit: string | null;
  status: 'geplant' | 'bestaetigt' | 'abgesagt';
  notiz: string | null;
  mitarbeiter_id: string;
  auftrag_id: string | null;
  kolonne_id: string | null;
  maschine_id: string | null;
  auftrag_name: string | null;
  maschine_name: string | null;
}

let zaehler = 0;

function einsatz(
  mitarbeiterId: string,
  datum: string,
  slot: Einsatz['slot'],
  opts: {
    auftrag?: [string, string];
    maschine?: [string, string];
    status?: Einsatz['status'];
    start?: string;
    ende?: string;
  } = {},
): Einsatz {
  zaehler += 1;
  return {
    id: `ffffffff-0000-4000-8000-${String(zaehler).padStart(12, '0')}`,
    datum,
    slot,
    start_zeit: opts.start ?? null,
    end_zeit: opts.ende ?? null,
    status: opts.status ?? 'geplant',
    notiz: null,
    mitarbeiter_id: mitarbeiterId,
    auftrag_id: opts.auftrag?.[0] ?? null,
    kolonne_id: null,
    maschine_id: opts.maschine?.[0] ?? null,
    auftrag_name: opts.auftrag?.[1] ?? null,
    maschine_name: opts.maschine?.[1] ?? null,
  };
}

const NORD: [string, string] = [AUFTRAG_NORD, 'Baustelle Nord'];
const SUED: [string, string] = [AUFTRAG_SUED, 'Baustelle Süd'];
const HALLE: [string, string] = [AUFTRAG_HALLE, 'Werkhalle 2'];
const BAGGER: [string, string] = [MASCHINE_BAGGER, 'Bagger 1'];
const RADLADER: [string, string] = [MASCHINE_RADLADER, 'Radlader'];

export const BOARD = {
  von: '2026-12-07',
  bis: '2026-12-13',
  optionen: {
    abteilungen: ['Montage', 'Verwaltung'],
    kolonnen: [
      { id: KOLLONNE_A, name: 'Kolonne A' },
      { id: KOLLONNE_B, name: 'Kolonne B' },
    ],
    auftraege: [
      { id: AUFTRAG_NORD, name: 'Baustelle Nord', status: 'aktiv' },
      { id: AUFTRAG_SUED, name: 'Baustelle Süd', status: 'aktiv' },
      { id: AUFTRAG_HALLE, name: 'Werkhalle 2', status: 'aktiv' },
    ],
    maschinen: [
      { id: MASCHINE_BAGGER, name: 'Bagger 1', nummer: 'BG-01' },
      { id: MASCHINE_RADLADER, name: 'Radlader', nummer: 'RL-04' },
    ],
    qualifikationen: [
      { id: QUALI_KRAN, name: 'Kranführer' },
      { id: QUALI_ELEKTRO, name: 'Elektriker' },
    ],
  },
  zeilen: [
    {
      mitarbeiter_id: ANNA,
      name: 'Anna Schmitt',
      abteilung: 'Montage',
      kolonne_id: KOLLONNE_A,
      kolonne_name: 'Kolonne A',
      qualifikation_id: QUALI_KRAN,
      qualifikation_name: 'Kranführer',
      abwesenheiten: [
        { von_datum: '2026-12-09', bis_datum: '2026-12-09', typ: 'krank', typ_label: 'Krankheit' },
      ],
      einsaetze: [
        einsatz(ANNA, '2026-12-07', 'tag', { auftrag: NORD, maschine: BAGGER, status: 'bestaetigt' }),
        einsatz(ANNA, '2026-12-08', 'frueh', { auftrag: SUED, status: 'bestaetigt' }),
        einsatz(ANNA, '2026-12-10', 'tag', { auftrag: HALLE }),
        einsatz(ANNA, '2026-12-10', 'spaet', { auftrag: HALLE }),
        einsatz(ANNA, '2026-12-11', 'tag', { auftrag: NORD, maschine: BAGGER }),
      ],
      konflikte: [
        {
          typ: 'doppelbelegung', mitarbeiter_id: ANNA, datum: '2026-12-10', slot: 'tag',
          text: 'Mitarbeiter ist im selben Slot doppelt eingeteilt',
        },
      ],
    },
    {
      mitarbeiter_id: BEN,
      name: 'Ben Weber',
      abteilung: 'Montage',
      kolonne_id: KOLLONNE_A,
      kolonne_name: 'Kolonne A',
      qualifikation_id: QUALI_ELEKTRO,
      qualifikation_name: 'Elektriker',
      abwesenheiten: [
        { von_datum: '2026-12-10', bis_datum: '2026-12-11', typ: 'urlaub', typ_label: 'Urlaub' },
      ],
      einsaetze: [
        einsatz(BEN, '2026-12-07', 'tag', { auftrag: SUED, status: 'bestaetigt' }),
        einsatz(BEN, '2026-12-08', 'tag', { auftrag: SUED }),
        einsatz(BEN, '2026-12-09', 'spaet', { auftrag: NORD }),
        einsatz(BEN, '2026-12-12', 'frueh', { auftrag: HALLE }),
      ],
      konflikte: [],
    },
    {
      mitarbeiter_id: CEM,
      name: 'Cem Yilmaz',
      abteilung: 'Montage',
      kolonne_id: KOLLONNE_B,
      kolonne_name: 'Kolonne B',
      qualifikation_id: QUALI_KRAN,
      qualifikation_name: 'Kranführer',
      abwesenheiten: [],
      einsaetze: [
        einsatz(CEM, '2026-12-07', 'nacht', { auftrag: NORD, start: '22:00', ende: '06:00' }),
        einsatz(CEM, '2026-12-08', 'nacht', { auftrag: NORD, start: '22:00', ende: '06:00' }),
        einsatz(CEM, '2026-12-09', 'nacht', { auftrag: SUED, start: '22:00', ende: '06:00' }),
        einsatz(CEM, '2026-12-11', 'spaet', { auftrag: HALLE }),
      ],
      konflikte: [],
    },
    {
      mitarbeiter_id: DANA,
      name: 'Dana Klein',
      abteilung: 'Verwaltung',
      kolonne_id: null,
      kolonne_name: null,
      qualifikation_id: null,
      qualifikation_name: null,
      abwesenheiten: [],
      einsaetze: [
        einsatz(DANA, '2026-12-07', 'tag', { auftrag: HALLE }),
        einsatz(DANA, '2026-12-08', 'tag', { auftrag: HALLE }),
        einsatz(DANA, '2026-12-09', 'tag', { auftrag: HALLE }),
        einsatz(DANA, '2026-12-10', 'tag', { auftrag: HALLE }),
        einsatz(DANA, '2026-12-11', 'tag', { auftrag: HALLE, status: 'bestaetigt' }),
      ],
      konflikte: [],
    },
    {
      mitarbeiter_id: EMIL,
      name: 'Emil Fischer',
      abteilung: 'Montage',
      kolonne_id: KOLLONNE_B,
      kolonne_name: 'Kolonne B',
      qualifikation_id: QUALI_ELEKTRO,
      qualifikation_name: 'Elektriker',
      abwesenheiten: [],
      einsaetze: [
        einsatz(EMIL, '2026-12-07', 'tag', { auftrag: SUED, maschine: RADLADER }),
        einsatz(EMIL, '2026-12-09', 'tag', { auftrag: SUED, maschine: RADLADER }),
      ],
      konflikte: [
        {
          typ: 'maschinenkonflikt', mitarbeiter_id: EMIL, datum: '2026-12-07', slot: 'tag',
          text: 'Maschine ist im selben Slot doppelt belegt',
        },
      ],
    },
    {
      mitarbeiter_id: FRIDA,
      name: 'Frida Wolf',
      abteilung: 'Verwaltung',
      kolonne_id: null,
      kolonne_name: null,
      qualifikation_id: null,
      qualifikation_name: null,
      abwesenheiten: [],
      einsaetze: [],
      konflikte: [],
    },
  ],
};

export const ANSICHTEN = [
  {
    id: '11111111-0000-4000-8000-000000000001',
    name: 'Werkhalle Montage',
    konfig: {
      filter: { abteilung: 'Montage' },
      zoom: 'woche', thema: 'hell', modus: 'auftrag',
      zeilenhoehe: 'komfort', startDatum: '2026-12-07',
    },
  },
  {
    id: '11111111-0000-4000-8000-000000000002',
    name: 'Nur Konflikte',
    konfig: {
      filter: { nur_konflikte: true },
      zoom: 'woche', thema: 'kontrast', modus: 'status',
      zeilenhoehe: 'kompakt', startDatum: '2026-12-07',
    },
  },
];

export const MONITOR_BOARD = {
  von: '2026-12-08',
  bis: '2026-12-14',
  generiert_am: '2026-12-08T09:15:00Z',
  zeilen: [
    {
      name: 'Anna Schmitt',
      kolonne_name: 'Kolonne A',
      abteilung: 'Montage',
      einsaetze: [
        { datum: '2026-12-08', slot: 'frueh', status: 'bestaetigt', auftrag_name: 'Baustelle Süd', maschine_name: null },
        { datum: '2026-12-10', slot: 'tag', status: 'geplant', auftrag_name: 'Werkhalle 2', maschine_name: null },
      ],
      abwesenheiten: [{ von_datum: '2026-12-09', bis_datum: '2026-12-09', label: 'Abwesend' }],
    },
    {
      name: 'Ben Weber',
      kolonne_name: 'Kolonne A',
      abteilung: 'Montage',
      einsaetze: [
        { datum: '2026-12-08', slot: 'tag', status: 'geplant', auftrag_name: 'Baustelle Süd', maschine_name: null },
        { datum: '2026-12-09', slot: 'spaet', status: 'geplant', auftrag_name: 'Baustelle Nord', maschine_name: null },
      ],
      abwesenheiten: [{ von_datum: '2026-12-10', bis_datum: '2026-12-11', label: 'Abwesend' }],
    },
    {
      name: 'Cem Yilmaz',
      kolonne_name: 'Kolonne B',
      abteilung: 'Montage',
      einsaetze: [
        { datum: '2026-12-08', slot: 'nacht', status: 'bestaetigt', auftrag_name: 'Baustelle Nord', maschine_name: 'Bagger 1' },
        { datum: '2026-12-09', slot: 'nacht', status: 'geplant', auftrag_name: 'Baustelle Süd', maschine_name: 'Bagger 1' },
      ],
      abwesenheiten: [],
    },
    {
      name: 'Dana Klein',
      kolonne_name: null,
      abteilung: 'Verwaltung',
      einsaetze: [
        { datum: '2026-12-08', slot: 'tag', status: 'bestaetigt', auftrag_name: 'Werkhalle 2', maschine_name: null },
        { datum: '2026-12-09', slot: 'tag', status: 'bestaetigt', auftrag_name: 'Werkhalle 2', maschine_name: null },
      ],
      abwesenheiten: [],
    },
    {
      name: 'Emil Fischer',
      kolonne_name: 'Kolonne B',
      abteilung: 'Montage',
      einsaetze: [
        { datum: '2026-12-08', slot: 'tag', status: 'geplant', auftrag_name: 'Baustelle Süd', maschine_name: 'Radlader' },
      ],
      abwesenheiten: [],
    },
  ],
};
