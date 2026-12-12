/**
 * Fixtures fuer den MS3-Visual-Proof.
 *
 * Alle Daten sind erfunden, aber in Form und Bedeutung identisch mit den
 * echten API-Antworten (app/schemas/{kalender,korrektur}.py,
 * routers/audit_objekt.py). Damit zeigt der Screenshot die echte
 * Komponente mit realistischen Zustaenden — inklusive Fehlbuchung,
 * ArbZG-Verstoss, Rueckfrage und Export-Sperre.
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

const MITARBEITER_ID = '12345678-1234-1234-1234-123456789012';

/** Stempel-Konto (Meine Zeit): Backoffice-Rollen sind vom Stempelbereich
 * ausgeschlossen (MS11-Trennung) — Tests mit eigenen Zeitbloecken fahren
 * als Mitarbeiter, mit der ID der Historie-Eintraege. */
export const STAMPEL_USER = {
  id: MITARBEITER_ID,
  email: 'lukas@demo.local',
  vorname: 'Lukas',
  nachname: 'Monteur',
  rolle: 'mitarbeiter',
  tenant_id: TENANT,
  erfasst_eigene_zeit: true,
};

/** Kolonnenfuehrer-Variante fuer Verwaltungs-Aktionen am eigenen Zeitkonto
 * (Klon-Button nur fuer admin/kolonnenfuehrer, Stempelbereich trotzdem offen). */
export const KOLONNENFUEHRER_USER = { ...STAMPEL_USER, rolle: 'kolonnenführer' };

type Entry = {
  id: string;
  typ: string;
  timestamp: string;
  timestamp_gerundet: string;
  notiz?: string | null;
  user_id: string;
  is_manual: boolean;
  created_at: string;
  herkunft?: string;
};

function entry(
  id: string,
  typ: string,
  timestamp: string,
  extras: Partial<Entry> = {}
): Entry {
  return {
    id,
    typ,
    timestamp,
    timestamp_gerundet: timestamp,
    notiz: null,
    user_id: MITARBEITER_ID,
    is_manual: false,
    created_at: timestamp,
    herkunft: 'stempel',
    ...extras,
  };
}

export const HISTORY: Entry[] = [
  entry('e-1', 'kommen', '2026-11-02T08:00:00+01:00'),
  entry('e-2', 'pause_start', '2026-11-02T12:00:00+01:00'),
  entry('e-3', 'pause_ende', '2026-11-02T12:30:00+01:00'),
  entry('e-4', 'gehen', '2026-11-02T16:30:00+01:00', {
    notiz: 'Baustelle Nord, Material abgeholt',
  }),
  entry('e-5', 'kommen', '2026-11-03T07:55:00+01:00'),
  entry('e-6', 'gehen', '2026-11-03T12:10:00+01:00'),
  entry('e-7', 'kommen', '2026-11-04T08:05:00+01:00'),
  entry('e-8', 'gehen', '2026-11-04T17:05:00+01:00', {
    herkunft: 'korrektur',
  }),
  entry('e-9', 'dienstgang', '2026-11-05T09:00:00+01:00', {
    notiz: 'Werkzeug zum Schärfen',
  }),
  entry('e-10', 'kommen', '2026-11-06T08:00:00+01:00'),
];

const TAGE = [
  '2026-11-01',
  '2026-11-02',
  '2026-11-03',
  '2026-11-04',
  '2026-11-05',
  '2026-11-06',
  '2026-11-07',
  '2026-11-08',
  '2026-11-09',
  '2026-11-10',
  '2026-11-11',
  '2026-11-12',
  '2026-11-13',
  '2026-11-14',
];

const WOCHENTAGE = ['So', 'Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa'];

function zelle(status: string, netto = 0, extra: Record<string, unknown> = {}) {
  return {
    status,
    netto_stunden: netto,
    pausen_minuten: netto > 6 ? 30 : 0,
    fehlbuchungen: [],
    hinweise: [],
    export_gesperrt: false,
    export_sperre_grund: null,
    korrektur_offen: 0,
    ...extra,
  };
}

function zeile(
  id: string,
  name: string,
  kolonne: string,
  werte: Record<string, string>
) {
  const tage: Record<string, unknown> = {};
  TAGE.forEach((datum, index) => {
    const wert = werte[datum] ?? (index % 7 === 0 || index % 7 === 6 ? 'frei' : 'fehlt');
    if (wert === 'vollstaendig') tage[datum] = zelle('vollstaendig', 7.5);
    else if (wert === 'arbzg')
      tage[datum] = zelle('arbzg', 10.5, {
        hinweise: ['10.5h netto überschreiten die 10-Stunden-Grenze (ArbZG §3)'],
      });
    else if (wert === 'offen')
      tage[datum] = zelle('offen', 3.2, {
        fehlbuchungen: ['Offene Schicht (Kommen ohne Gehen)'],
      });
    else if (wert === 'gesperrt')
      tage[datum] = zelle('vollstaendig', 7.5, {
        export_gesperrt: true,
        export_sperre_grund: 'Offener Korrekturantrag zu einem Eintrag des Tages',
        korrektur_offen: 1,
      });
    else if (wert === 'abwesend') tage[datum] = zelle('abwesend', 0);
    else if (wert === 'unvollstaendig')
      tage[datum] = zelle('unvollstaendig', 4.1, {
        fehlbuchungen: ['Gehen ohne Kommen um 17:10'],
      });
    else tage[datum] = zelle(wert, 0);
  });
  return { id, name, kolonne_id: null, kolonne_name: kolonne, tage };
}

export const MATRIX = {
  von_datum: '2026-11-01',
  bis_datum: '2026-11-14',
  tage: TAGE.map((datum) => {
    const tag = new Date(`${datum}T12:00:00`);
    return {
      datum,
      wochentag: WOCHENTAGE[tag.getDay()],
      ist_wochenende: tag.getDay() === 0 || tag.getDay() === 6,
      ist_feiertag: false,
      feiertag: null,
      ist_heute: false,
    };
  }),
  mitarbeiter: [
    zeile('m-1', 'Max Mustermann', 'Kolonne Nord', {
      '2026-11-02': 'vollstaendig',
      '2026-11-03': 'vollstaendig',
      '2026-11-04': 'arbzg',
      '2026-11-05': 'vollstaendig',
      '2026-11-06': 'gesperrt',
      '2026-11-09': 'vollstaendig',
      '2026-11-10': 'abwesend',
      '2026-11-11': 'abwesend',
      '2026-11-12': 'vollstaendig',
      '2026-11-13': 'offen',
    }),
    zeile('m-2', 'Erika Beispiel', 'Kolonne Nord', {
      '2026-11-02': 'vollstaendig',
      '2026-11-03': 'unvollstaendig',
      '2026-11-04': 'vollstaendig',
      '2026-11-05': 'vollstaendig',
      '2026-11-06': 'vollstaendig',
      '2026-11-09': 'vollstaendig',
      '2026-11-10': 'vollstaendig',
      '2026-11-11': 'vollstaendig',
      '2026-11-12': 'abwesend',
      '2026-11-13': 'vollstaendig',
    }),
    zeile('m-3', 'Jonas Muster', 'Kolonne Süd', {
      '2026-11-02': 'vollstaendig',
      '2026-11-03': 'vollstaendig',
      '2026-11-04': 'vollstaendig',
      '2026-11-05': 'arbzg',
      '2026-11-06': 'vollstaendig',
      '2026-11-09': 'fehlt',
      '2026-11-10': 'vollstaendig',
      '2026-11-11': 'vollstaendig',
      '2026-11-12': 'vollstaendig',
      '2026-11-13': 'vollstaendig',
    }),
  ],
  legende: {
    vollstaendig: { label: 'Vollständig', ton: 'gruen', beschreibung: 'Arbeitszeit und Pausen sind gebucht' },
    offen: { label: 'Offene Schicht', ton: 'blau', beschreibung: 'Kommen ohne Gehen' },
    unvollstaendig: { label: 'Unvollständig', ton: 'orange', beschreibung: 'Stempel ohne Gegenstück' },
    arbzg: { label: 'ArbZG-Verstoß', ton: 'rot', beschreibung: 'Tageshöchstzeit oder Pausenpflicht verletzt' },
    fehlt: { label: 'Fehlbuchung', ton: 'rot', beschreibung: 'Arbeitstag ohne Stempel und ohne Abwesenheit' },
    abwesend: { label: 'Abwesend', ton: 'violett', beschreibung: 'Urlaub, Krankmeldung oder sonstige Abwesenheit' },
    frei: { label: 'Frei', ton: 'grau', beschreibung: 'Wochenende oder Feiertag' },
    zukunft: { label: 'Zukunft', ton: 'grau', beschreibung: 'Tag liegt nach heute' },
  },
  generiert_am: '2026-12-08T12:00:00Z',
};

const ARBZG = {
  schweregrad: 'verstoss',
  vorher_schweregrad: 'ok',
  tag: '2026-11-02',
  vorher: {
    netto_stunden: 7.5,
    pausen_minuten: 30,
    max_ueberschreitung: false,
    pausen_pflicht_minuten: 30,
    pausen_fehlbetrag_minuten: 0,
  },
  nachher: {
    netto_stunden: 7.58,
    pausen_minuten: 25,
    max_ueberschreitung: false,
    pausen_pflicht_minuten: 30,
    pausen_fehlbetrag_minuten: 5,
  },
  regeln: ['ArbZG_4_Pausenpflicht'],
  hinweise: [
    'Nachher: Pause 25 Min, vorgeschrieben sind 30 Min (ArbZG §4) — es fehlen 5 Min.',
  ],
};

export function antrag(
  id: string,
  overrides: Record<string, unknown> = {}
): Record<string, unknown> {
  return {
    id,
    zeiteintrag_id: 'e-2',
    user_id: MITARBEITER_ID,
    user_name: 'Max Mustermann',
    feld: 'timestamp',
    alt_wert: { wert: '2026-11-02T12:10:00+01:00' },
    neu_wert: { wert: '2026-11-02T12:06:00+01:00' },
    grund: 'Pause begann tatsächlich um 12:06, Stempel wurde zu spät gedrückt',
    status: 'offen',
    rueckfrage: null,
    antwort: null,
    entscheidung_notiz: null,
    entschieden_von: null,
    entschieden_von_name: null,
    entschieden_am: null,
    created_at: '2026-11-03T09:15:00+01:00',
    updated_at: '2026-11-03T09:15:00+01:00',
    diff: [
      {
        feld: 'timestamp',
        label: 'Zeitpunkt',
        alt: '2026-11-02T12:10:00+01:00',
        neu: '2026-11-02T12:06:00+01:00',
      },
    ],
    arbzg: ARBZG,
    zeiteintrag: {
      id: 'e-2',
      typ: 'pause_start',
      timestamp: '2026-11-02T12:10:00+01:00',
      timestamp_gerundet: '2026-11-02T12:10:00+01:00',
      notiz: null,
      is_storniert: false,
      herkunft: 'stempel',
    },
    korrigierter_eintrag_id: null,
    ...overrides,
  };
}

export const INBOX = {
  items: [
    antrag('k-1'),
    antrag('k-2', {
      id: 'k-2',
      user_id: '11111111-1111-1111-1111-111111111111',
      user_name: 'Erika Beispiel',
      status: 'rueckfrage',
      rueckfrage: 'Welche Tätigkeit wurde während der Pause ausgeführt?',
      antwort: null,
      grund: 'Pause war kürzer, ich habe nur 25 Minuten gemacht',
      created_at: '2026-11-04T10:30:00+01:00',
      updated_at: '2026-11-04T11:00:00+01:00',
    }),
  ],
  gesamt: 2,
  offen: 1,
  rueckfrage: 1,
};

export const EIGENE_KORREKTUREN = {
  items: [
    antrag('k-3', {
      status: 'abgelehnt',
      entschieden_von_name: 'Rita Sachbearbeitung',
      entschieden_am: '2026-11-05T08:40:00+01:00',
      entscheidung_notiz: 'Der Stempel ist durch den Terminal-Log gedeckt.',
      arbzg: null,
    }),
    antrag('k-4', {
      status: 'freigegeben',
      entschieden_von_name: 'Rita Sachbearbeitung',
      entschieden_am: '2026-11-06T09:10:00+01:00',
      korrigierter_eintrag_id: 'e-8',
      arbzg: null,
    }),
  ],
  gesamt: 2,
  offen: 0,
  rueckfrage: 0,
};

const OBJEKT_ITEMS = [
  {
    id: 'a-3',
    sequence_number: 44,
    aktion: 'edit_zeiteintrag',
    entitaet_typ: 'zeiteintrag',
    entitaet_id: 'e-4',
    user_id: ADMIN_USER.id,
    user_name: 'Rita Sachbearbeitung',
    timestamp: '2026-11-03T16:12:00+01:00',
    alt_wert: { notiz: null },
    neuer_wert: { notiz: 'Baustelle Nord, Material abgeholt' },
    previous_hash: '9f1c2d3e4a5b6c7d8e9f0a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f',
    current_hash: '1a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6f708192a3b4c5d6e7f80',
    hash_version: 2,
    ip_adresse: '192.0.2.12',
  },
  {
    id: 'a-2',
    sequence_number: 43,
    aktion: 'korrektur_neueintrag',
    entitaet_typ: 'zeiteintrag',
    entitaet_id: 'e-4',
    user_id: ADMIN_USER.id,
    user_name: 'Rita Sachbearbeitung',
    timestamp: '2026-11-03T15:58:00+01:00',
    alt_wert: { timestamp: '2026-11-02T16:20:00+01:00' },
    neuer_wert: {
      timestamp: '2026-11-02T16:30:00+01:00',
      korrektur_von_id: 'e-4-alt',
      grund: 'Stempel zu früh gedrückt',
    },
    previous_hash: '8e0b1c2d3e4a5b6c7d8e9f0a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5',
    current_hash: '9f1c2d3e4a5b6c7d8e9f0a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f',
    hash_version: 2,
    ip_adresse: '192.0.2.12',
  },
  {
    id: 'a-1',
    sequence_number: 42,
    aktion: 'clockin',
    entitaet_typ: 'zeiteintrag',
    entitaet_id: 'e-4',
    user_id: MITARBEITER_ID,
    user_name: 'Max Mustermann',
    timestamp: '2026-11-02T16:20:00+01:00',
    alt_wert: null,
    neuer_wert: { typ: 'gehen', timestamp: '2026-11-02T16:20:00+01:00' },
    previous_hash: '7d9a0b1c2d3e4a5b6c7d8e9f0a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e',
    current_hash: '8e0b1c2d3e4a5b6c7d8e9f0a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5',
    hash_version: 2,
    ip_adresse: '192.0.2.31',
  },
];

export const AUDIT_HEALTH = {
  total_entries: 312,
  valid_entries: 312,
  invalid_entries: 0,
  integrity_percentage: 100,
};

export const AUDIT_REPORT = {
  tenant_id: TENANT,
  total_entries: 312,
  valid_entries: 312,
  invalid_entries: 0,
  integrity_percentage: 100,
  first_tampered_entry: null,
  check_timestamp: '2026-12-08T12:05:00Z',
  entries: [
    {
      entry_id: 'a-3',
      sequence_number: 44,
      is_valid: true,
      error_message: null,
      timestamp: '2026-11-03T16:12:00+01:00',
    },
    {
      entry_id: 'a-2',
      sequence_number: 43,
      is_valid: true,
      error_message: null,
      timestamp: '2026-11-03T15:58:00+01:00',
    },
  ],
};

export const AUDIT_CHAIN = OBJEKT_ITEMS.map((eintrag) => ({
  ...eintrag,
  tenant_id: TENANT,
  block_type: 'CHAINED',
}));

export const OBJEKT_HISTORIE = {
  entitaet_typ: 'zeiteintrag',
  entitaet_id: 'e-4',
  gesamt: OBJEKT_ITEMS.length,
  items: OBJEKT_ITEMS,
};

export const MITARBEITER_OPTIONEN = [
  { id: MITARBEITER_ID, name: 'Max Mustermann', kolonne_id: null },
  { id: '11111111-1111-1111-1111-111111111111', name: 'Erika Beispiel', kolonne_id: null },
  { id: '22222222-2222-2222-2222-222222222222', name: 'Jonas Muster', kolonne_id: null },
];
