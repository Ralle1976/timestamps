/**
 * Zeitachse der AbwesenheitsMatrix — pure Datums-Helfer ohne React-Anteil.
 * Ausgelagert aus AbwesenheitsMatrix.tsx, damit die Komponente unter der
 * 500-Zeilen-Grenze bleibt.
 */
export type MatrixSpanne = '1w' | '2w' | '4w' | 'monat';

export const SPANNEN: { key: MatrixSpanne; label: string }[] = [
  { key: '1w', label: '1 Woche' },
  { key: '2w', label: '2 Wochen' },
  { key: '4w', label: '4 Wochen' },
  { key: 'monat', label: 'Monat' },
];

export const WOCHENTAGE = ['So', 'Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa'];
const MONATE = [
  'Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun',
  'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez',
];

export function toIso(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export function parseIso(iso: string): Date {
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(y, m - 1, d);
}

function addDays(d: Date, n: number): Date {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
}

function mondayOf(d: Date): Date {
  const day = d.getDay();
  const diff = day === 0 ? -6 : 1 - day;
  return addDays(d, diff);
}

export function computeRange(anchor: Date, spanne: MatrixSpanne): { von: string; bis: string; label: string } {
  if (spanne === 'monat') {
    const start = new Date(anchor.getFullYear(), anchor.getMonth(), 1);
    const end = new Date(anchor.getFullYear(), anchor.getMonth() + 1, 0);
    return {
      von: toIso(start),
      bis: toIso(end),
      label: `${MONATE[start.getMonth()]} ${start.getFullYear()}`,
    };
  }
  const days = spanne === '1w' ? 7 : spanne === '2w' ? 14 : 28;
  const start = mondayOf(anchor);
  const end = addDays(start, days - 1);
  return {
    von: toIso(start),
    bis: toIso(end),
    label: `${String(start.getDate()).padStart(2, '0')}.${String(start.getMonth() + 1).padStart(2, '0')}. – ${String(end.getDate()).padStart(2, '0')}.${String(end.getMonth() + 1).padStart(2, '0')}.${end.getFullYear()}`,
  };
}

export function stepAnchor(anchor: Date, spanne: MatrixSpanne, dir: -1 | 1): Date {
  if (spanne === 'monat') {
    return new Date(anchor.getFullYear(), anchor.getMonth() + dir, 1);
  }
  const step = spanne === '1w' ? 7 : spanne === '2w' ? 14 : 28;
  return addDays(anchor, dir * step);
}
