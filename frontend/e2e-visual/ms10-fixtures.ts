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

export const AUFTRAG_NORD = 'aaaaaaaa-0000-4000-8000-000000000001';
export const AUFTRAG_SUED = 'aaaaaaaa-0000-4000-8000-000000000002';
export const AUFTRAG_HALLE = 'aaaaaaaa-0000-4000-8000-000000000003';
export const MASCHINE_BAGGER = 'bbbbbbbb-0000-4000-8000-000000000001';
export const MASCHINE_RADLADER = 'bbbbbbbb-0000-4000-8000-000000000002';
export const KOLLONNE_A = 'cccccccc-0000-4000-8000-000000000001';
export const KOLLONNE_B = 'cccccccc-0000-4000-8000-000000000002';
export const QUALI_KRAN = 'dddddddd-0000-4000-8000-000000000001';
export const QUALI_ELEKTRO = 'dddddddd-0000-4000-8000-000000000002';

export const ANNA = 'eeeeeeee-0000-4000-8000-000000000001';
export const BEN = 'eeeeeeee-0000-4000-8000-000000000002';
export const CEM = 'eeeeeeee-0000-4000-8000-000000000003';
export const DANA = 'eeeeeeee-0000-4000-8000-000000000004';
export const EMIL = 'eeeeeeee-0000-4000-8000-000000000005';
export const FRIDA = 'eeeeeeee-0000-4000-8000-000000000006';
export const FAHRZEUG_SPRINTER = 'abababab-0000-4000-8000-000000000001';
export const FAHRZEUG_KIPPER = 'abababab-0000-4000-8000-000000000002';

interface Einsatz {
  id: string;
  datum: string;
  slot: 'tag' | 'frueh' | 'spaet' | 'nacht';
  start_zeit: string | null;
  end_zeit: string | null;
  status: 'geplant' | 'bestaetigt' | 'abgesagt';
  notiz: string | null;
  mitarbeiter_id: string | null;
  ressource_id: string | null;
  ressource_name: string | null;
  auftrag_id: string | null;
  kolonne_id: string | null;
  maschine_id: string | null;
  auftrag_name: string | null;
  maschine_name: string | null;
}

let zaehler = 0;

function einsatz(
  mitarbeiterId: string | null,
  datum: string,
  slot: Einsatz['slot'],
  opts: {
    auftrag?: [string, string];
    maschine?: [string, string];
    ressource?: [string, string];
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
    ressource_id: opts.ressource?.[0] ?? null,
    ressource_name: opts.ressource?.[1] ?? null,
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

/** Auftrags-Dock des Planers (Planer 2.0): erfundene Zahlen in der Form von AuftragDockOut. */
export const AUFTRAGS_DOCK = [
  {
    id: AUFTRAG_NORD, nummer: 'B-2418', name: 'Baustelle Nord', ort: 'Hamburg', kunde: 'Hafenbau Nord GmbH',
    status: 'aktiv', intern: false, start_datum: '2026-11-02', ende_datum: '2026-12-18',
    soll_stunden: 120, ist_stunden: 48, plan_stunden: 32, rest_stunden: 72,
    qualifikationen: ['Kranführer'], geraete: ['Bagger 1'], mitarbeiter_zaehler: 3,
  },
  {
    id: AUFTRAG_SUED, nummer: 'B-2420', name: 'Baustelle Süd', ort: 'Lüneburg', kunde: 'Stadtwerke Lüneburg',
    status: 'aktiv', intern: false, start_datum: '2026-12-01', ende_datum: '2027-01-15',
    soll_stunden: 80, ist_stunden: 20, plan_stunden: 16, rest_stunden: 60,
    qualifikationen: [], geraete: [], mitarbeiter_zaehler: 3,
  },
  {
    id: AUFTRAG_HALLE, nummer: null, name: 'Werkhalle 2', ort: 'Betriebshof', kunde: null,
    status: 'aktiv', intern: true, start_datum: null, ende_datum: null,
    soll_stunden: null, ist_stunden: 24, plan_stunden: 16, rest_stunden: 12,
    qualifikationen: [], geraete: [], mitarbeiter_zaehler: 1,
  },
];

export const BOARD = {
  von: '2026-12-07',
  bis: '2026-12-13',
  auftrags_dock: AUFTRAGS_DOCK,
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
      zeile_id: ANNA,
      ressource_typ: 'mitarbeiter',
      mitarbeiter_id: ANNA,
      kennzeichen: null,
      kategorie: null,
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
      zeile_id: BEN,
      ressource_typ: 'mitarbeiter',
      mitarbeiter_id: BEN,
      kennzeichen: null,
      kategorie: null,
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
      zeile_id: CEM,
      ressource_typ: 'mitarbeiter',
      mitarbeiter_id: CEM,
      kennzeichen: null,
      kategorie: null,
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
      zeile_id: DANA,
      ressource_typ: 'mitarbeiter',
      mitarbeiter_id: DANA,
      kennzeichen: null,
      kategorie: null,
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
      zeile_id: EMIL,
      ressource_typ: 'mitarbeiter',
      mitarbeiter_id: EMIL,
      kennzeichen: null,
      kategorie: null,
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
      zeile_id: FRIDA,
      ressource_typ: 'mitarbeiter',
      mitarbeiter_id: FRIDA,
      kennzeichen: null,
      kategorie: null,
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
  ressourcen_zeilen: [
    {
      zeile_id: FAHRZEUG_SPRINTER,
      ressource_typ: 'fahrzeug',
      mitarbeiter_id: null,
      kennzeichen: 'TS-BA 123',
      kategorie: 'Transportfahrzeug',
      name: 'Sprinter Kastenwagen',
      abteilung: null,
      kolonne_id: KOLLONNE_A,
      kolonne_name: 'Kolonne A',
      qualifikation_id: null,
      qualifikation_name: null,
      abwesenheiten: [],
      einsaetze: [
        einsatz(null, '2026-12-08', 'tag', { auftrag: NORD, ressource: [FAHRZEUG_SPRINTER, 'Sprinter Kastenwagen'], status: 'bestaetigt' }),
        einsatz(null, '2026-12-09', 'tag', { auftrag: NORD, ressource: [FAHRZEUG_SPRINTER, 'Sprinter Kastenwagen'] }),
      ],
      konflikte: [],
    },
    {
      zeile_id: FAHRZEUG_KIPPER,
      ressource_typ: 'fahrzeug',
      mitarbeiter_id: null,
      kennzeichen: 'TS-BA 456',
      kategorie: 'Kipper',
      name: 'Kipper 7t',
      abteilung: null,
      kolonne_id: null,
      kolonne_name: null,
      qualifikation_id: null,
      qualifikation_name: null,
      abwesenheiten: [],
      einsaetze: [
        einsatz(null, '2026-12-08', 'tag', { auftrag: SUED, ressource: [FAHRZEUG_KIPPER, 'Kipper 7t'] }),
        einsatz(null, '2026-12-08', 'tag', { auftrag: HALLE, ressource: [FAHRZEUG_KIPPER, 'Kipper 7t'] }),
      ],
      konflikte: [
        {
          typ: 'doppelbelegung', mitarbeiter_id: null, datum: '2026-12-08', slot: 'tag',
          text: 'Ressource ist im selben Slot doppelt eingeteilt',
        },
      ],
    },
    {
      zeile_id: MASCHINE_BAGGER,
      ressource_typ: 'maschine',
      mitarbeiter_id: null,
      kennzeichen: 'BG-01',
      kategorie: null,
      name: 'Bagger 1',
      abteilung: null,
      kolonne_id: KOLLONNE_B,
      kolonne_name: 'Kolonne B',
      qualifikation_id: null,
      qualifikation_name: null,
      abwesenheiten: [],
      einsaetze: [
        einsatz(null, '2026-12-10', 'tag', { auftrag: HALLE, ressource: [MASCHINE_BAGGER, 'Bagger 1'] }),
      ],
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
