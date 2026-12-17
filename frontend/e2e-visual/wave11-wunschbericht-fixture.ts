/**
 * Wunschbericht-Fixtures fuer den Wave-11-Visual-Proof: Spaltenkatalog,
 * erfundene Buchungen und Stempelungen sowie die Auswertung dazu.
 *
 * Alles ist erfunden, in Form aber identisch mit den echten Antworten aus
 * backend/app/services/wunschbericht_spalten.py (fester Katalog) und
 * wunschbericht_service.py (Filter -> Gruppierung -> Formatierung).
 * GET /analytics/wunschbericht/spalten, POST /analytics/wunschbericht,
 * POST /analytics/wunschbericht/export.
 */

type QuellenAngabe = 'beide' | 'buchungen' | 'stempelungen';

/** Katalog 1:1 aus wunschbericht_spalten.py (SPALTEN, in Reihenfolge). */
const SPALTEN_KATALOG: Array<[key: string, label: string, art: string, quellen: QuellenAngabe, aggregate: boolean]> = [
  ['mitarbeiter', 'Mitarbeiter', 'text', 'beide', false],
  ['personalnummer', 'Personalnummer', 'text', 'beide', false],
  ['abteilung', 'Abteilung', 'text', 'beide', false],
  ['kolonne', 'Kolonne', 'text', 'beide', false],
  ['auftrag', 'Auftrag', 'text', 'beide', false],
  ['auftrag_nummer', 'Auftragsnummer', 'text', 'beide', false],
  ['kunde', 'Kunde', 'text', 'beide', false],
  ['tag', 'Tag', 'datum', 'beide', false],
  ['wochentag', 'Wochentag', 'text', 'beide', false],
  ['woche', 'Kalenderwoche', 'zahl', 'beide', false],
  ['monat', 'Monat', 'text', 'beide', false],
  ['jahr', 'Jahr', 'zahl', 'beide', false],
  ['storniert', 'Storniert', 'bool', 'beide', false],
  ['leistung', 'Leistung', 'text', 'buchungen', false],
  ['start', 'Start', 'zeit', 'buchungen', false],
  ['ende', 'Ende', 'zeit', 'buchungen', false],
  ['dauer_stunden', 'Stunden', 'stunden', 'buchungen', false],
  ['ist_produktiv', 'Produktiv', 'bool', 'buchungen', false],
  ['ist_bezahlt', 'Bezahlt', 'bool', 'buchungen', false],
  ['unproduktiv_grund', 'Unproduktiv-Grund', 'text', 'buchungen', false],
  ['typ', 'Stempelart', 'text', 'stempelungen', false],
  ['zeit', 'Stempelzeit', 'zeit', 'stempelungen', false],
  ['herkunft', 'Herkunft', 'text', 'stempelungen', false],
  ['manuell', 'Nachgetragen', 'bool', 'stempelungen', false],
  ['drift_sekunden', 'Uhrenabweichung (s)', 'zahl', 'stempelungen', false],
  ['anzahl', 'Anzahl', 'zahl', 'beide', true],
  ['summe_stunden', 'Summe Stunden', 'stunden', 'buchungen', true],
  ['durchschnitt_stunden', 'Ø Stunden', 'stunden', 'buchungen', true],
  ['min_stunden', 'Min. Stunden', 'stunden', 'buchungen', true],
  ['max_stunden', 'Max. Stunden', 'stunden', 'buchungen', true],
  ['erste_start', 'Erster Start', 'zeit', 'beide', true],
  ['letztes_ende', 'Letztes Ende', 'zeit', 'buchungen', true],
];

const SPALTE: Record<string, { label: string; art: string }> = Object.fromEntries(
  SPALTEN_KATALOG.map(([key, label, art]) => [key, { label, art }])
);

const VERGLEICHE = ['eq', 'ne', 'in', 'not_in', 'lt', 'le', 'gt', 'ge', 'between', 'ist_null', 'nicht_null'];

export const KATALOG = {
  spalten: SPALTEN_KATALOG.map(([key, label, art, quellen, aggregate]) => ({
    key,
    label,
    art,
    quellen: quellen === 'beide' ? ['buchungen', 'stempelungen'] : [quellen],
    aggregate,
  })),
  operatoren: [
    { key: 'eq', label: 'ist', werte: 1 },
    { key: 'ne', label: 'ist nicht', werte: 1 },
    { key: 'in', label: 'ist eines von', werte: 3 },
    { key: 'not_in', label: 'ist keines von', werte: 3 },
    { key: 'lt', label: 'kleiner', werte: 1 },
    { key: 'le', label: 'kleiner oder gleich', werte: 1 },
    { key: 'gt', label: 'größer', werte: 1 },
    { key: 'ge', label: 'größer oder gleich', werte: 1 },
    { key: 'between', label: 'zwischen', werte: 2 },
    { key: 'contains', label: 'enthält', werte: 1 },
    { key: 'ist_null', label: 'ist leer', werte: 0 },
    { key: 'nicht_null', label: 'ist nicht leer', werte: 0 },
  ],
  operatoren_je_art: {
    text: ['eq', 'ne', 'in', 'not_in', 'contains', 'ist_null', 'nicht_null'],
    zahl: VERGLEICHE,
    stunden: VERGLEICHE,
    datum: VERGLEICHE,
    zeit: VERGLEICHE,
    bool: ['eq', 'ne'],
  },
  max_zeitraum_tage: 366,
  max_zeilen: 5000,
};

type ZelleWert = string | number | boolean | null;
type DatenZeile = Record<string, ZelleWert>;

const MIT_ARBEITER_STAMM: Record<string, { personalnummer: string; abteilung: string; kolonne: string }> = {
  'Petra Baumann': { personalnummer: '1044', abteilung: 'Tiefbau', kolonne: 'Kolonne Nord' },
  'Tomas Demmwald': { personalnummer: '1087', abteilung: 'Rohbau', kolonne: 'Kolonne Nord' },
  'Ivo Kessler': { personalnummer: '1092', abteilung: 'Rohbau', kolonne: 'Kolonne Süd' },
  'Marta Roth': { personalnummer: '1110', abteilung: 'GaLaBau', kolonne: 'Kolonne Süd' },
};

const AUFTRAG_2418 = { auftrag: 'Neubau Mehrfamilienhaus Lindenstraße', auftrag_nummer: 'A-2418', kunde: 'Wohnbau Beispiel GmbH' };
const AUFTRAG_2430 = { auftrag: 'Sanierung Tiefgarage Hafenkai', auftrag_nummer: 'A-2430', kunde: 'Hafenbau Beispiel AG' };
const AUFTRAG_2441 = { auftrag: 'Malerarbeiten Foyer', auftrag_nummer: 'A-2441', kunde: 'Beispiel Maler KG' };

function buchung(name: string, auftrag: typeof AUFTRAG_2418, tag: string, wochentag: string, leistung: string, start: string, ende: string, dauer: number): DatenZeile {
  return {
    ...MIT_ARBEITER_STAMM[name],
    mitarbeiter: name,
    ...auftrag,
    tag,
    wochentag,
    woche: 50,
    monat: '2026-12',
    jahr: 2026,
    storniert: false,
    leistung,
    start,
    ende,
    dauer_stunden: dauer,
    ist_produktiv: true,
    ist_bezahlt: true,
    unproduktiv_grund: null,
  };
}

/** Elf erfundene Buchungen; zwei davon (Kunde ohne „Bau“) fallen unter dem Filter raus. */
const BUCHUNGEN: DatenZeile[] = [
  buchung('Petra Baumann', AUFTRAG_2418, '2026-12-14', 'Montag', 'Mauerwerk erstellen', '07:12', '16:36', 8.0),
  buchung('Petra Baumann', AUFTRAG_2418, '2026-12-15', 'Dienstag', 'Mauerwerk erstellen', '07:05', '15:35', 7.5),
  buchung('Petra Baumann', AUFTRAG_2418, '2026-12-16', 'Mittwoch', 'Bodenplatte betonieren', '07:00', '16:04', 8.0),
  buchung('Petra Baumann', AUFTRAG_2441, '2026-12-09', 'Mittwoch', 'Anstrich Foyer', '08:00', '12:00', 4.0),
  buchung('Tomas Demmwald', AUFTRAG_2430, '2026-12-14', 'Montag', 'Instandsetzung Decke', '06:55', '15:56', 8.0),
  buchung('Tomas Demmwald', AUFTRAG_2430, '2026-12-15', 'Dienstag', 'Instandsetzung Decke', '06:58', '15:59', 8.0),
  buchung('Tomas Demmwald', AUFTRAG_2430, '2026-12-16', 'Mittwoch', 'Kernbohrungen Wände', '07:10', '14:25', 7.25),
  buchung('Ivo Kessler', AUFTRAG_2418, '2026-12-15', 'Dienstag', 'Bodenplatte betonieren', '06:50', '13:50', 6.5),
  buchung('Ivo Kessler', AUFTRAG_2418, '2026-12-16', 'Mittwoch', 'Mauerwerk erstellen', '07:02', '14:02', 7.0),
  buchung('Marta Roth', AUFTRAG_2430, '2026-12-16', 'Mittwoch', 'Kernbohrungen Wände', '08:03', '16:33', 8.0),
  buchung('Marta Roth', AUFTRAG_2441, '2026-12-10', 'Donnerstag', 'Anstrich Foyer', '08:00', '11:30', 3.5),
];

const STEMPELUNGEN: DatenZeile[] = [
  { mitarbeiter: 'Petra Baumann', tag: '2026-12-14', wochentag: 'Montag', storniert: false, typ: 'Kommen', zeit: '06:58', herkunft: 'Kiosk', manuell: false, drift_sekunden: 12 },
  { mitarbeiter: 'Ivo Kessler', tag: '2026-12-15', wochentag: 'Dienstag', storniert: false, typ: 'Gehen', zeit: '23:12', herkunft: 'Manuell nachgetragen', manuell: true, drift_sekunden: null },
  { mitarbeiter: 'Marta Roth', tag: '2026-12-16', wochentag: 'Mittwoch', storniert: true, typ: 'Pause Start', zeit: '12:30', herkunft: 'App', manuell: false, drift_sekunden: 4 },
];

export interface SpecEingang {
  quelle: string;
  spalten: string[];
  filter: Array<{ spalte: string; operator: string; wert?: ZelleWert | ZelleWert[]; wert_2?: ZelleWert }>;
  gruppiere_nach: string[];
  von: string;
  bis: string;
}

const MONATE = ['Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember'];

/** dezimal_de: deutsches Komma, zwei Stellen. */
function deZahl(wert: number): string {
  return wert.toFixed(2).replace('.', ',');
}

function deDatum(iso: string): string {
  const [jahr, monat, tag] = iso.split('-');
  return `${tag}.${monat}.${jahr}`;
}

/** format_wert aus wunschbericht_spalten.py, soweit der Proof es braucht. */
function zelle(key: string, wert: ZelleWert): string | null {
  if (wert === null || wert === undefined) return null;
  if (key === 'woche') return `KW ${wert}`;
  if (key === 'monat') {
    const [jahr, monat] = String(wert).split('-');
    return `${MONATE[Number(monat) - 1]} ${jahr}`;
  }
  const art = SPALTE[key]?.art;
  if (art === 'bool') return wert ? 'ja' : 'nein';
  if (art === 'stunden') return deZahl(Number(wert));
  if (art === 'datum') return deDatum(String(wert));
  return String(wert);
}

function aggregat(key: string, gruppenZeilen: DatenZeile[]): ZelleWert {
  const stunden = gruppenZeilen.map((z) => Number(z.dauer_stunden ?? 0));
  const summe = stunden.reduce((a, b) => a + b, 0);
  if (key === 'anzahl') return gruppenZeilen.length;
  if (key === 'summe_stunden') return summe;
  if (key === 'durchschnitt_stunden') return summe / gruppenZeilen.length;
  if (key === 'min_stunden') return Math.min(...stunden);
  if (key === 'max_stunden') return Math.max(...stunden);
  if (key === 'erste_start') return gruppenZeilen.map((z) => String(z.start ?? '')).filter(Boolean).sort()[0] ?? null;
  if (key === 'letztes_ende') return gruppenZeilen.map((z) => String(z.ende ?? '')).filter(Boolean).sort().pop() ?? null;
  return gruppenZeilen[0]?.[key] ?? null;
}

/** Baut die Antwort wie wunschbericht_service.py: Filter -> Gruppierung -> Formatierung. */
export function wunschberichtAntwort(spec: SpecEingang): {
  spalten: string[];
  zeilen: Array<Array<string | null>>;
  zeilen_anzahl: number;
  zeitraum: string;
  gruppiert_nach: string[];
} {
  let zeilen = spec.quelle === 'stempelungen' ? STEMPELUNGEN : BUCHUNGEN;
  for (const regel of spec.filter) {
    if (regel.operator === 'contains' && typeof regel.wert === 'string') {
      const nadel = regel.wert.toLowerCase();
      zeilen = zeilen.filter((z) => String(z[regel.spalte] ?? '').toLowerCase().includes(nadel));
    }
  }

  let ergebnis: Array<Array<ZelleWert>>;
  if (spec.gruppiere_nach.length > 0) {
    const gruppen = new Map<string, DatenZeile[]>();
    for (const z of zeilen) {
      const schluessel = spec.gruppiere_nach.map((k) => String(z[k] ?? '')).join('\u0000');
      gruppen.set(schluessel, [...(gruppen.get(schluessel) ?? []), z]);
    }
    ergebnis = [...gruppen.entries()]
      .sort(([a], [b]) => a.localeCompare(b, 'de'))
      .map(([, gruppenZeilen]) => spec.spalten.map((key) => aggregat(key, gruppenZeilen)));
  } else {
    ergebnis = zeilen.map((z) => spec.spalten.map((key) => z[key] ?? null));
  }

  return {
    spalten: spec.spalten.map((key) => SPALTE[key]?.label ?? key),
    zeilen: ergebnis.map((zeile) => zeile.map((wert, i) => zelle(spec.spalten[i], wert))),
    zeilen_anzahl: ergebnis.length,
    zeitraum: `${deDatum(spec.von)} – ${deDatum(spec.bis)}`,
    gruppiert_nach: spec.gruppiere_nach.map((key) => SPALTE[key]?.label ?? key),
  };
}
