/**
 * Gemeinsame Bezeichnungen für Antragsarten und -status (AntragList, AntragApprovalPanel).
 */
import type { ApplicationStatus } from '../../types';

export const ANTRAG_TYP_LABELS: Record<string, string> = {
  urlaub: 'Urlaub (U)',
  krank: 'Krank mit LFZ ≤ 6 W. (K)',
  krank_ohne_lfz: 'Krank ohne LFZ > 6 W. (K0)',
  fza: 'Überstundenabbau (ÜA)',
  gleitzeit: 'Überstundenabbau / Gleitzeit (ÜA)',
  sonderurlaub: 'Sonderurlaub (SF)',
  unbezahlt: 'Unbezahlte Freistellung (SF)',
  kind_krank: 'Kind-Krank (SF)',
  berufsschule: 'Berufsschule (SF)',
  fortbildung: 'Fortbildung (SF)',
  mutterschutz: 'Mutterschutz (SF)',
  elternzeit: 'Elternzeit (SF)',
  kurzarbeit: 'Kurzarbeit (SF)',
  saison_kug: 'Saison-KUG (SF)',
};

export const STATUS_OPTIONS: Array<{ value: '' | ApplicationStatus; label: string }> = [
  { value: '', label: 'Alle Status' },
  { value: 'offen', label: 'Offen' },
  { value: 'gegenvorschlag', label: 'Gegenvorschlag' },
  { value: 'genehmigt', label: 'Genehmigt' },
  { value: 'abgelehnt', label: 'Abgelehnt' },
  { value: 'zurückgezogen', label: 'Zurückgezogen' },
  { value: 'storniert', label: 'Storniert' },
  { value: 'angezeigt', label: 'Angezeigt (Krankmeldung)' },
];

/** Eine Nachkommastelle mit Komma; „—" statt undefined/NaN. */
export function formatDezimalzahl(wert: number | null | undefined): string {
  if (wert === null || wert === undefined || !Number.isFinite(wert)) return '—';
  return wert.toFixed(1).replace('.', ',');
}

export function formatAntragTage(tage: number | null | undefined): string {
  const zahl = formatDezimalzahl(tage);
  return zahl === '—' ? zahl : `${zahl} Tage`;
}

export function formatStunden(stunden: number | null | undefined): string {
  const zahl = formatDezimalzahl(stunden);
  return zahl === '—' ? zahl : `${zahl} Std.`;
}
