/**
 * Deutsche gesetzliche Feiertage (MS 10 SOLL-Ressourcenplaner).
 * Reine Berechnung ohne Abhaengigkeit: Ostern nach Meeus/Jones/Butcher,
 * Bundesland-Tabelle fuer die regionalen Feiertage. Ergebnis wird im
 * Board zum Schraffieren und im Serien-Popover zum Aussparen genutzt.
 */
export const BUNDESLAENDER = [
  'DE', 'BW', 'BY', 'BE', 'BB', 'HB', 'HH', 'HE',
  'MV', 'NI', 'NW', 'RP', 'SL', 'SN', 'ST', 'SH', 'TH',
] as const;
export type Bundesland = (typeof BUNDESLAENDER)[number];

export const BUNDESLAND_LABEL: Record<Bundesland, string> = {
  DE: 'Deutschland gesamt', BW: 'Baden-Württemberg', BY: 'Bayern',
  BE: 'Berlin', BB: 'Brandenburg', HB: 'Bremen', HH: 'Hamburg',
  HE: 'Hessen', MV: 'Mecklenburg-Vorpommern', NI: 'Niedersachsen',
  NW: 'Nordrhein-Westfalen', RP: 'Rheinland-Pfalz', SL: 'Saarland',
  SN: 'Sachsen', ST: 'Sachsen-Anhalt', SH: 'Schleswig-Holstein', TH: 'Thüringen',
};

/** Osterfest-Fixdatum (gregorianisch, 1583+). */
function osterSonntag(jahr: number): Date {
  const a = jahr % 19;
  const b = Math.floor(jahr / 100);
  const c = jahr % 100;
  const d = Math.floor(b / 4);
  const e = b % 4;
  const f = Math.floor((b + 8) / 25);
  const g = Math.floor((b - f + 1) / 3);
  const h = (19 * a + b - d - g + 15) % 30;
  const i = Math.floor(c / 4);
  const k = c % 4;
  const l = (32 + 2 * e + 2 * i - h - k) % 7;
  const m = Math.floor((a + 11 * h + 22 * l) / 451);
  const monat = Math.floor((h + l - 7 * m + 114) / 31);
  const tag = ((h + l - 7 * m + 114) % 31) + 1;
  return new Date(Date.UTC(jahr, monat - 1, tag));
}

function plusTage(d: Date, n: number): Date {
  const x = new Date(d.getTime());
  x.setUTCDate(x.getUTCDate() + n);
  return x;
}

function iso(d: Date): string {
  return d.toISOString().slice(0, 10);
}

interface FixFeiertag { monat: number; tag: number; laender: Bundesland[]; name: string; }

const FIXE: FixFeiertag[] = [
  { monat: 1, tag: 1, laender: [...BUNDESLAENDER], name: 'Neujahr' },
  { monat: 1, tag: 6, laender: ['BW', 'BY', 'ST'], name: 'Heilige Drei Könige' },
  { monat: 5, tag: 1, laender: [...BUNDESLAENDER], name: 'Tag der Arbeit' },
  { monat: 10, tag: 3, laender: [...BUNDESLAENDER], name: 'Tag der Deutschen Einheit' },
  { monat: 12, tag: 25, laender: [...BUNDESLAENDER], name: '1. Weihnachtstag' },
  { monat: 12, tag: 26, laender: [...BUNDESLAENDER], name: '2. Weihnachtstag' },
];

/** Bewegliche + verbleibende regionale Fixe werden je Land gefiltert. */
const FIXE_REGIONAL: FixFeiertag[] = [
  { monat: 3, tag: 8, laender: ['BE', 'MV'], name: 'Internationaler Frauentag' },
  { monat: 8, tag: 15, laender: ['SL'], name: 'Mariä Himmelfahrt' },
  { monat: 9, tag: 20, laender: ['TH'], name: 'Weltkindertag' },
  { monat: 10, tag: 31, laender: ['BB', 'HB', 'HH', 'MV', 'NI', 'NW', 'RP', 'SN', 'ST', 'SH', 'TH'], name: 'Reformationstag' },
  { monat: 11, tag: 1, laender: ['BW', 'BY', 'NW', 'RP', 'SL'], name: 'Allerheiligen' },
];

/** Alle Feiertage eines Jahres fuer ein Bundesland (ISO-Datum -> Name). */
export function feiertageJahr(jahr: number, land: Bundesland): Record<string, string> {
  const ost = osterSonntag(jahr);
  const map: Record<string, string> = {};
  const add = (d: Date, name: string) => { map[iso(d)] = name; };
  for (const f of [...FIXE, ...FIXE_REGIONAL]) {
    if (f.laender.includes(land)) add(new Date(Date.UTC(jahr, f.monat - 1, f.tag)), f.name);
  }
  add(plusTage(ost, -2), 'Karfreitag');
  add(plusTage(ost, 1), 'Ostermontag');
  add(plusTage(ost, 39), 'Christi Himmelfahrt');
  add(plusTage(ost, 50), 'Pfingstmontag');
  if (['BW', 'BY', 'HE', 'NW', 'RP', 'SL'].includes(land)) {
    add(plusTage(ost, 60), 'Fronleichnam');
  }
  if (land === 'SN') {
    // 1. Advent = erster Sonntag nach 23.11.; Buß- und Bettag = Advent-11
    const advent = new Date(Date.UTC(jahr, 10, 24));
    advent.setUTCDate(advent.getUTCDate() + ((7 - advent.getUTCDay()) % 7));
    add(plusTage(advent, -11), 'Buß- und Bettag');
  }
  return map;
}

const JAHR_CACHE = new Map<string, Record<string, string>>();

/** Cached Feiertags-Karte (Range-Rendering ruft pro Tag auf). */
export function feiertageFuer(isoVon: string, isoBis: string, land: Bundesland): Record<string, string> {
  const out: Record<string, string> = {};
  for (let jahr = Number(isoVon.slice(0, 4)); jahr <= Number(isoBis.slice(0, 4)); jahr++) {
    const key = `${jahr}:${land}`;
    let karte = JAHR_CACHE.get(key);
    if (!karte) {
      karte = feiertageJahr(jahr, land);
      JAHR_CACHE.set(key, karte);
    }
    Object.assign(out, karte);
  }
  return out;
}

/** 0 = Sonntag (ISO-Wochentag, Date.getUTCDay). */
export function istSonntag(isoDatum: string): boolean {
  return new Date(`${isoDatum}T00:00:00Z`).getUTCDay() === 0;
}
