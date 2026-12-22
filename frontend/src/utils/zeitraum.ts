/**
 * Zeitraum-Regeln, die Forensik-Zeitachse und Wunschbericht teilen:
 * Kalendertage zählen, den Zeitraum prüfen, einen Tag verschieben.
 * Alles in UTC-Rechnung - Datumsangaben ohne Uhrzeit dürfen nicht durch
 * Sommerzeit oder Ortszeit einen Tag verrutschen.
 */

const TAG_MS = 86_400_000;

/** Obergrenze in Kalendertagen, die das Backend für Forensik und Wunschbericht setzt */
export const MAX_ZEITRAUM_TAGE = 366;

function alsUtc(tag: string): number {
  const teile = /^(\d{4})-(\d{2})-(\d{2})$/.exec(tag);
  return teile ? Date.UTC(Number(teile[1]), Number(teile[2]) - 1, Number(teile[3])) : NaN;
}

/** Kalendertage von `von` bis `bis`, beide Enden eingeschlossen. */
export function anzahlTage(von: string, bis: string): number {
  return Math.round((alsUtc(bis) - alsUtc(von)) / TAG_MS) + 1;
}

/** Klartext, wenn der Zeitraum nicht trägt; null heißt gültig. Ohne `maxTage`
 * bleibt die Länge unbegrenzt (die Kollisionsprüfung zählt nicht). */
export function pruefeZeitraum(von: string, bis: string, maxTage?: number): string | null {
  if (!von || !bis) return 'Von- und Bis-Datum angeben.';
  const tage = anzahlTage(von, bis);
  if (Number.isNaN(tage)) return 'Datum im Format JJJJ-MM-TT angeben.';
  if (tage <= 0) return 'Das Von-Datum liegt nach dem Bis-Datum.';
  if (maxTage !== undefined && tage > maxTage) {
    return `Der Zeitraum umfasst ${tage} Tage, höchstens sind ${maxTage} Tage möglich.`;
  }
  return null;
}

/** Kalendertag um `tage` Tage versetzt; ein ungültiger Tag bleibt, wie er ist. */
export function verschiebeTag(tag: string, tage: number): string {
  const start = alsUtc(tag);
  return Number.isNaN(start) ? tag : new Date(start + tage * TAG_MS).toISOString().slice(0, 10);
}
