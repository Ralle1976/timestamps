/**
 * Kalender-Arithmetik des VR-Leitstands: Wochen Montag–Sonntag in lokaler Zeit.
 * Alle Rechnungen laufen über den Ortsmittag, damit die Sommerzeit-Umstellung
 * keinen Tag verschiebt.
 */
const WOCHENTAG = ['So', 'Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa'];
const MONAT = ['Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez'];

function mittag(iso: string): Date {
  return new Date(`${iso}T12:00:00`);
}

export function isoDatum(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

export function plusTage(iso: string, tage: number): string {
  const d = mittag(iso);
  d.setDate(d.getDate() + tage);
  return isoDatum(d);
}

export function montagDerWoche(iso: string): string {
  return plusTage(iso, -((mittag(iso).getDay() + 6) % 7));
}

export function tageZwischen(von: string, bis: string): string[] {
  const tage: string[] = [];
  for (let tag = von; tag <= bis; tag = plusTage(tag, 1)) tage.push(tag);
  return tage;
}

/** ISO-Woche: die Woche, die den ersten Donnerstag enthält, ist Woche 1. */
export function kalenderwoche(iso: string): number {
  const d = mittag(iso);
  const donnerstag = new Date(d);
  donnerstag.setDate(d.getDate() + 4 - (d.getDay() || 7));
  const jahresstart = new Date(donnerstag.getFullYear(), 0, 1);
  return Math.ceil(((donnerstag.getTime() - jahresstart.getTime()) / 86400000 + 1) / 7);
}

export function istWochenende(iso: string): boolean {
  const tag = mittag(iso).getDay();
  return tag === 0 || tag === 6;
}

/** „Di 08.12.“ für den Wand-Kopf. */
export function tagLabel(iso: string): string {
  const d = mittag(iso);
  return `${WOCHENTAG[d.getDay()]} ${String(d.getDate()).padStart(2, '0')}.${String(d.getMonth() + 1).padStart(2, '0')}.`;
}

/** „7. – 13. Dez 2026“ bzw. „28. Dez 2026 – 3. Jan 2027“. */
export function wocheLabel(von: string, bis: string): string {
  const a = mittag(von);
  const b = mittag(bis);
  const bisText = `${b.getDate()}. ${MONAT[b.getMonth()]} ${b.getFullYear()}`;
  return a.getMonth() === b.getMonth()
    ? `${a.getDate()}. – ${bisText}`
    : `${a.getDate()}. ${MONAT[a.getMonth()]} ${a.getFullYear()} – ${bisText}`;
}
