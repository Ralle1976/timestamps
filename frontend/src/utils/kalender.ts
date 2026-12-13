/**
 * Kalender-Helfer (MS3) — reine Funktionen, direkt testbar.
 *
 * Alle Tagesgrenzen sind LOKALE Kalendertage: der Server liefert UTC-
 * Zeitstempel, die Ansicht zeigt sie in der Zeitzone des Browsers. Die
 * Wochen beginnen montags (Mo–So), wie im Auftrag gefordert.
 */

import type { UserRole, ZeitEntry } from '../types';

export type KalenderAnsicht = 'tag' | 'liste' | 'woche' | 'monat' | 'team';

export const ANSICHTEN: { id: KalenderAnsicht; label: string }[] = [
  { id: 'tag', label: 'Tag' },
  { id: 'liste', label: 'Liste' },
  { id: 'woche', label: 'Woche' },
  { id: 'monat', label: 'Monat' },
  { id: 'team', label: 'Team-Matrix' },
];

/**
 * Startansicht je Rolle: die Verwaltung sieht zuerst das Team, alle anderen
 * ihre eigene Woche. Die Seite uebernimmt den Wert nur beim Oeffnen — ein
 * bewusstes Umschalten bleibt danach bestehen.
 */
export function standardAnsicht(rolle?: UserRole | null): KalenderAnsicht {
  return rolle === 'admin' || rolle === 'kolonnenführer' ? 'team' : 'woche';
}

/** ISO-Datum (YYYY-MM-DD) als lokaler Kalendertag (kein UTC-Shift). */
export function parseLocalDate(iso: string): Date {
  const [jahr, monat, tag] = iso.split('-').map(Number);
  return new Date(jahr, (monat ?? 1) - 1, tag ?? 1);
}

export function toIsoDate(datum: Date): string {
  const jahr = datum.getFullYear();
  const monat = String(datum.getMonth() + 1).padStart(2, '0');
  const tag = String(datum.getDate()).padStart(2, '0');
  return `${jahr}-${monat}-${tag}`;
}

export function addDays(datum: Date, tage: number): Date {
  const kopie = new Date(datum);
  kopie.setDate(kopie.getDate() + tage);
  return kopie;
}

/** Montag der Woche, in der `datum` liegt (lokale Zeit). */
export function startOfWeek(datum: Date): Date {
  const kopie = new Date(datum.getFullYear(), datum.getMonth(), datum.getDate());
  const versatz = (kopie.getDay() + 6) % 7; // So=0 -> 6, Mo=1 -> 0
  return addDays(kopie, -versatz);
}

export function weekDays(start: Date): Date[] {
  return Array.from({ length: 7 }, (_, i) => addDays(start, i));
}

/** Alle Wochen (Mo–So), die den Zeitraum schneiden. */
export function weeksIntersecting(von: Date, bis: Date): Date[][] {
  const wochen: Date[][] = [];
  let start = startOfWeek(von);
  while (start <= bis) {
    wochen.push(weekDays(start));
    start = addDays(start, 7);
  }
  return wochen;
}

/** Alle Tage des Zeitraums als ISO-Datum — Basis der Tagesansicht. */
export function tageImZeitraum(von: string, bis: string): string[] {
  const tage: string[] = [];
  let cursor = parseLocalDate(von);
  const ende = parseLocalDate(bis);
  while (cursor <= ende) {
    tage.push(toIsoDate(cursor));
    cursor = addDays(cursor, 1);
  }
  return tage;
}

export interface MonatsRaster {
  jahr: number;
  monat: number; // 0-basiert
  label: string;
  /** 6 Wochen x 7 Tage; null = Tag ausserhalb des Monats. */
  wochen: (Date | null)[][];
}

const MONATSNAMEN = [
  'Januar',
  'Februar',
  'März',
  'April',
  'Mai',
  'Juni',
  'Juli',
  'August',
  'September',
  'Oktober',
  'November',
  'Dezember',
];

export function monthGrid(jahr: number, monat: number): (Date | null)[][] {
  const erster = new Date(jahr, monat, 1);
  const letzter = new Date(jahr, monat + 1, 0);
  const start = startOfWeek(erster);
  const letzteWoche = startOfWeek(letzter);
  const anzahlWochen =
    Math.round((letzteWoche.getTime() - start.getTime()) / (7 * 24 * 3600 * 1000)) + 1;

  const wochen: (Date | null)[][] = [];
  let cursor = start;
  for (let woche = 0; woche < anzahlWochen; woche += 1) {
    const zeile: (Date | null)[] = [];
    for (let tag = 0; tag < 7; tag += 1) {
      const imMonat = cursor.getMonth() === monat && cursor.getFullYear() === jahr;
      zeile.push(imMonat ? new Date(cursor) : null);
      cursor = addDays(cursor, 1);
    }
    wochen.push(zeile);
  }
  return wochen;
}

/** Alle Monate, die den Zeitraum schneiden. */
export function monthsInRange(von: Date, bis: Date): MonatsRaster[] {
  const monate: MonatsRaster[] = [];
  let jahr = von.getFullYear();
  let monat = von.getMonth();
  while (
    jahr < bis.getFullYear() ||
    (jahr === bis.getFullYear() && monat <= bis.getMonth())
  ) {
    monate.push({
      jahr,
      monat,
      label: `${MONATSNAMEN[monat]} ${jahr}`,
      wochen: monthGrid(jahr, monat),
    });
    monat += 1;
    if (monat > 11) {
      monat = 0;
      jahr += 1;
    }
  }
  return monate;
}

/** Lokales Kalenderdatum eines ISO-Zeitstempels (YYYY-MM-DD). */
export function entryLocalDate(timestamp: string): string {
  return toIsoDate(new Date(timestamp));
}

export function minutesSinceMidnight(timestamp: string): number {
  const datum = new Date(timestamp);
  return datum.getHours() * 60 + datum.getMinutes() + datum.getSeconds() / 60;
}

export interface ZeitBlock {
  art: 'arbeit' | 'pause' | 'offen';
  startMin: number;
  endeMin: number;
  typ: string;
  label: string;
}

const TYP_LABEL: Record<string, string> = {
  kommen: 'Kommen',
  gehen: 'Gehen',
  pause_start: 'Pause',
  pause_ende: 'Pause Ende',
  dienstgang: 'Dienstgang',
};

function sortiert(entries: ZeitEntry[]): ZeitEntry[] {
  return [...entries].sort(
    (a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime()
  );
}

/**
 * Zeitbloecke eines Tages: kommen→gehen als Arbeitsblock, pause_start→
 * pause_ende als Pause. Eine offene Schicht laeuft bis jetzt (bzw. bis
 * Tagesende, wenn der Tag in der Vergangenheit liegt).
 */
export function bloeckeFuerTag(entries: ZeitEntry[], jetzt: Date = new Date()): ZeitBlock[] {
  const bloecke: ZeitBlock[] = [];
  const tagesEnde = 24 * 60;
  let offenerStart: number | null = null;
  let offenerPauseStart: number | null = null;

  for (const entry of sortiert(entries)) {
    const minuten = minutesSinceMidnight(entry.timestamp);
    if (entry.typ === 'kommen') {
      if (offenerStart !== null) {
        bloecke.push({
          art: 'offen',
          startMin: offenerStart,
          endeMin: minuten,
          typ: 'kommen',
          label: 'Kommen ohne Gehen',
        });
      }
      offenerStart = minuten;
    } else if (entry.typ === 'gehen') {
      if (offenerStart !== null) {
        bloecke.push({
          art: 'arbeit',
          startMin: offenerStart,
          endeMin: minuten,
          typ: 'arbeit',
          label: 'Arbeitszeit',
        });
        offenerStart = null;
      }
    } else if (entry.typ === 'pause_start') {
      offenerPauseStart = minuten;
    } else if (entry.typ === 'pause_ende' && offenerPauseStart !== null) {
      bloecke.push({
        art: 'pause',
        startMin: offenerPauseStart,
        endeMin: minuten,
        typ: 'pause',
        label: 'Pause',
      });
      offenerPauseStart = null;
    }
  }

  const tag = entries.length > 0 ? new Date(entries[0].timestamp) : jetzt;
  const istHeute = toIsoDate(tag) === toIsoDate(jetzt);
  if (offenerStart !== null) {
    const ende = istHeute
      ? Math.min(minutesSinceMidnight(jetzt.toISOString()), tagesEnde)
      : tagesEnde;
    if (ende > offenerStart) {
      bloecke.push({
        art: 'offen',
        startMin: offenerStart,
        endeMin: ende,
        typ: 'offen',
        label: 'Offene Schicht',
      });
    }
  }
  if (offenerPauseStart !== null) {
    bloecke.push({
      art: 'pause',
      startMin: offenerPauseStart,
      endeMin: Math.max(offenerPauseStart, Math.min(minutesSinceMidnight(jetzt.toISOString()), tagesEnde)),
      typ: 'pause_offen',
      label: 'Laufende Pause',
    });
  }

  // Nach Startzeit sortiert: DOM-Reihenfolge = Lesereihenfolge, und die
  // Pause liegt beim Ueberlappen ueber dem Arbeitsblock.
  return bloecke.sort((a, b) => a.startMin - b.startMin || a.endeMin - b.endeMin);
}

/** Stunden aus Sekunden, deutsches Dezimalkomma. */
export function formatStunden(sekunden: number): string {
  const stunden = sekunden / 3600;
  return `${stunden.toFixed(2).replace('.', ',')} h`;
}

export function typLabel(typ: string): string {
  return TYP_LABEL[typ] ?? typ;
}
