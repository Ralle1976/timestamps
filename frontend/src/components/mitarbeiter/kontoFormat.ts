/** Darstellung des Konten-Ledgers: Vorgänge, Beträge und Datum im Mitarbeiter-Drawer. */

export const VORGANG_LABELS: Record<string, string> = {
  auszahlung: 'Auszahlung',
  korrektur: 'Korrektur',
  uebertrag: 'Übertrag',
  verfall: 'Verfall',
  storno: 'Storno',
};

export function fmtDeNum(val: number | string, digits = 2, signed = false): string {
  const num = Number(val);
  const abs = Math.abs(num).toFixed(digits).replace('.', ',');
  if (signed) {
    return `${num >= 0 ? '+' : '-'}${abs}`;
  }
  return num < 0 ? `-${abs}` : abs;
}

export function fmtDateDE(iso?: string | null): string {
  if (!iso) return '';
  const m = iso.match(/^(\d{4})-(\d{2})-(\d{2})/);
  return m ? `${m[3]}.${m[2]}.${m[1]}` : iso;
}
