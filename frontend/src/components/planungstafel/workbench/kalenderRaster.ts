/**
 * Kalender-Raster der Planungs-Tafel (Planer 2.0): Horizont Woche /
 * 2 Wochen / Monat / Quartal, ISO-Kalenderwoche, Wochenbeginn Montag.
 * Gerechnet wird durchgaengig in UTC (ISO-Tage ohne Zeitzone).
 */
export type Horizont = 'woche' | 'zweiwochen' | 'monat' | 'quartal';

export const HORIZONTE: { id: Horizont; label: string }[] = [
  { id: 'woche', label: 'Woche' },
  { id: 'zweiwochen', label: '2 Wochen' },
  { id: 'monat', label: 'Monat' },
  { id: 'quartal', label: 'Quartal' },
];

const TAG_MS = 86400000;
const MONATE = [
  'Januar', 'Februar', 'März', 'April', 'Mai', 'Juni',
  'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember',
];

/** ISO-Wochentag 0 = Montag … 6 = Sonntag (wie `wochentage` der Zuweisung). */
export const ISO_WOCHENTAG_KURZ = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'];

export function wochentag(iso: string): number {
  return new Date(`${iso}T00:00:00Z`).getUTCDay();
}

/** ISO-Wochentag 0 = Montag … 6 = Sonntag. */
export function isoWochentag(iso: string): number {
  return (wochentag(iso) + 6) % 7;
}

export function addTage(iso: string, n: number): string {
  return new Date(Date.parse(`${iso}T00:00:00Z`) + n * TAG_MS).toISOString().slice(0, 10);
}

export function tageZwischen(von: string, bis: string): string[] {
  const out: string[] = [];
  for (let d = von; d <= bis; d = addTage(d, 1)) out.push(d);
  return out;
}

/** Erster Tag des Folgemonats. */
export function monatDanach(iso: string): string {
  return new Date(Date.UTC(Number(iso.slice(0, 4)), Number(iso.slice(5, 7)), 1)).toISOString().slice(0, 10);
}

/**
 * Teilt einen Zeitraum am Monatsanfang, sobald er laenger als `maxTage` ist —
 * der Batch-Endpunkt nimmt begrenzt viele Tage je Anfrage.
 */
export function amMonatsanfangTeilen(von: string, bis: string, maxTage: number): [string, string][] {
  if (tageZwischen(von, bis).length <= maxTage) return [[von, bis]];
  const stuecke: [string, string][] = [];
  let anfang = von;
  for (let m = monatDanach(von); m <= bis; m = monatDanach(m)) {
    stuecke.push([anfang, addTage(m, -1)]);
    anfang = m;
  }
  stuecke.push([anfang, bis]);
  return stuecke;
}

/** ISO-Kalenderwoche (donnerstagsbestimmt) mit KW-Jahr. */
export function isoKalenderwoche(iso: string): { kw: number; jahr: number } {
  const d = new Date(`${iso}T00:00:00Z`);
  const donnerstag = new Date(d);
  donnerstag.setUTCDate(d.getUTCDate() + 3 - ((d.getUTCDay() + 6) % 7));
  const jahr = donnerstag.getUTCFullYear();
  const jan4 = new Date(Date.UTC(jahr, 0, 4));
  const ersterDonnerstag = new Date(jan4);
  ersterDonnerstag.setUTCDate(jan4.getUTCDate() + 3 - ((jan4.getUTCDay() + 6) % 7));
  return {
    kw: 1 + Math.round((donnerstag.getTime() - ersterDonnerstag.getTime()) / (7 * TAG_MS)),
    jahr,
  };
}

/** Montag der Woche, in der `bezug` liegt. */
export function montagVon(iso: string): string {
  return addTage(iso, -isoWochentag(iso));
}

export function horizontStart(h: Horizont, bezug: string): string {
  return h === 'monat' ? `${bezug.slice(0, 7)}-01` : montagVon(bezug);
}

/** Quartal der Tafel: 13 volle Wochen ab Montag — rollierend wie die alte Zoomstufe. */
export const QUARTAL_TAGE = 91;

export function horizontEnde(h: Horizont, start: string): string {
  if (h === 'quartal') return addTage(start, QUARTAL_TAGE - 1);
  if (h !== 'monat') return addTage(start, h === 'woche' ? 6 : 13);
  return new Date(Date.UTC(Number(start.slice(0, 4)), Number(start.slice(5, 7)), 0))
    .toISOString().slice(0, 10);
}

export function horizontNav(h: Horizont, start: string, schritt: -1 | 1): string {
  if (h === 'quartal') return addTage(start, schritt * QUARTAL_TAGE);
  if (h !== 'monat') return addTage(start, schritt * (h === 'woche' ? 7 : 14));
  return new Date(Date.UTC(Number(start.slice(0, 4)), Number(start.slice(5, 7)) - 1 + schritt, 1))
    .toISOString().slice(0, 10);
}

export interface Woche { kw: number; jahr: number; tage: string[] }

/** Wochen (Mo-So) im Zeitraum; erste und letzte koennen abgeschnitten sein. */
export function wochenImZeitraum(von: string, bis: string): Woche[] {
  const out: Woche[] = [];
  for (let mo = montagVon(von); mo <= bis; mo = addTage(mo, 7)) {
    const so = addTage(mo, 6);
    out.push({
      ...isoKalenderwoche(mo),
      tage: tageZwischen(mo < von ? von : mo, so > bis ? bis : so),
    });
  }
  return out;
}

export function tagKurz(iso: string): string {
  return `${Number(iso.slice(8, 10))}.`;
}

export function tagMonat(iso: string): string {
  return `${Number(iso.slice(8, 10))}.${iso.slice(5, 7)}.`;
}

/** Tag mit Jahreszahl, z. B. „14.12.2026“. */
export function tagMonatJahr(iso: string): string {
  return `${Number(iso.slice(8, 10))}.${iso.slice(5, 7)}.${iso.slice(0, 4)}`;
}

/** Heutiges Datum als ISO-Tag in lokaler Zeitzone. */
export function isoHeute(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

export function monatLabel(iso: string): string {
  return `${MONATE[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`;
}

/** Drei Buchstaben je Monat fuer schmale Zellkoepfe. */
export const MONAT_KURZ = [
  'Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez',
];

export function monatKurz(iso: string): string {
  return `${MONAT_KURZ[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`;
}

export function horizontTitel(h: Horizont, start: string, ende: string): string {
  if (h === 'quartal') return `13 Wochen · ${tagMonatJahr(start)} – ${tagMonatJahr(ende)}`;
  if (h === 'monat') return monatLabel(start);
  const gleicherMonat = start.slice(0, 7) === ende.slice(0, 7);
  const kwA = isoKalenderwoche(start);
  const kwE = isoKalenderwoche(ende);
  const kw = kwA.kw === kwE.kw ? `KW ${kwA.kw}` : `KW ${kwA.kw}–${kwE.kw}`;
  return `${kw} · ${gleicherMonat ? tagKurz(start) : tagMonat(start)}–${tagMonat(ende)}`;
}
