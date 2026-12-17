/**
 * Zell-Farben der Tafel (Planer 2.0): Farbe ist Hinweis, Text ist Quelle.
 * Jeder Chip traegt eine 3-pt-Kante in der Farbe des gewaehlten Farbmodus
 * und behaelt seinen Text in Ink — lesbar auf Flaeche und Wochenend-Ton.
 */
import type { EinsatzOut, EinsatzStatus, ZeileOut } from '../../../services/planungstafelService';
import type { AuslastungStatus } from './auslastung';

export type Farbmodus = 'status' | 'auftrag' | 'qualifikation' | 'auslastung';

export const FARBMODI: { id: Farbmodus; label: string }[] = [
  { id: 'status', label: 'Status' },
  { id: 'auftrag', label: 'Auftrag' },
  { id: 'qualifikation', label: 'Qualifikation' },
  { id: 'auslastung', label: 'Auslastung' },
];

function hash(s: string): number {
  let h = 0;
  for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
  return h;
}

export function planIndex(schluessel: string): number {
  return (hash(schluessel) % 6) + 1;
}

const AUFTRAG: Record<number, string> = {
  1: 'border-l-plan-1 bg-plan-1/10',
  2: 'border-l-plan-2 bg-plan-2/10',
  3: 'border-l-plan-3 bg-plan-3/10',
  4: 'border-l-plan-4 bg-plan-4/10',
  5: 'border-l-plan-5 bg-plan-5/10',
  6: 'border-l-plan-6 bg-plan-6/10',
};

export const STATUS: Record<EinsatzStatus, string> = {
  geplant: 'border-l-primary-600 bg-primary-600/10',
  bestaetigt: 'border-l-success-600 bg-success-50',
  abgesagt: 'border-l-ink-border bg-transparent',
};

/** Die sechs Auftrags-Farben in Reihenfolge — fuer die Legende. */
export const PLAN_FARBE: string[] = [1, 2, 3, 4, 5, 6].map((i) => AUFTRAG[i]);

export const LAST: Record<AuslastungStatus, string> = {
  unterbucht: 'border-l-plan-under bg-plan-under/10',
  passt: 'border-l-success-600 bg-success-50',
  ueberbucht: 'border-l-danger-600 bg-danger-50',
  frei: 'border-l-ink-border bg-transparent',
};

export const LAST_TEXT: Record<AuslastungStatus, string> = {
  unterbucht: 'text-plan-under',
  passt: 'text-ink-muted',
  ueberbucht: 'text-danger-600',
  frei: 'text-ink-muted',
};

export const LAST_BAR: Record<AuslastungStatus, string> = {
  unterbucht: 'bg-plan-under',
  passt: 'bg-primary-600',
  ueberbucht: 'bg-danger-600',
  frei: 'bg-ink-border',
};

/** Kante und Flaeche eines Einsatz-Chips im gewaehlten Farbmodus. */
export function chipFarbe(
  modus: Farbmodus, einsatz: EinsatzOut, zeile: ZeileOut, last: AuslastungStatus,
): string {
  if (einsatz.status === 'abgesagt') return STATUS.abgesagt;
  switch (modus) {
    case 'status':
      return STATUS[einsatz.status];
    case 'auftrag':
      return AUFTRAG[planIndex(einsatz.auftrag_id ?? 'ohne')];
    case 'qualifikation':
      return AUFTRAG[planIndex(zeile.qualifikation_id ?? 'ohne')];
    case 'auslastung':
      return LAST[last];
  }
}
