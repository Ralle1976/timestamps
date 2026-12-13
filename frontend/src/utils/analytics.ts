/**
 * Analytics-Formatierung und SVG-Geometrie (pur, ohne DOM/React).
 * Die Balkenberechnung ist bewusst hier und nicht im Chart, damit sie
 * ohne Browser testbar bleibt.
 */

import type { ComplianceStatus } from '../types/analytics';

export function formatStunden(wert: number): string {
  const gerundet = Math.round((Number.isFinite(wert) ? wert : 0) * 100) / 100;
  return `${gerundet.toFixed(2).replace('.', ',')} Std`;
}

export function formatSaldo(wert: number): string {
  const gerundet = Math.round((Number.isFinite(wert) ? wert : 0) * 100) / 100;
  const vorzeichen = gerundet > 0 ? '+' : '';
  return `${vorzeichen}${gerundet.toFixed(2).replace('.', ',')} Std`;
}

export type SaldoTendenz = 'positiv' | 'negativ' | 'neutral';

export function saldoTendenz(wert: number): SaldoTendenz {
  if (wert > 0) return 'positiv';
  if (wert < 0) return 'negativ';
  return 'neutral';
}

export const COMPLIANCE_LABEL: Record<ComplianceStatus, string> = {
  gruen: 'ArbZG konform',
  gelb: 'Prüfen (Sonn-/Feiertag)',
  rot: 'ArbZG-Verstoß',
  keine_daten: 'Keine Daten',
};

export interface Balken {
  label: string;
  value: number;
  x: number;
  y: number;
  width: number;
  height: number;
  centerX: number;
  art: 'ist' | 'soll';
}

export interface BalkenGeometrie {
  bars: Balken[];
  max: number;
  width: number;
  height: number;
  baseline: number;
}

export interface BalkenOptionen {
  width?: number;
  height?: number;
  paddingTop?: number;
  paddingBottom?: number;
  paddingX?: number;
  groupGap?: number;
  barGap?: number;
}

/**
 * Gruppierte Balken (Ist/Soll) als SVG-Koordinaten.
 * Negative oder fehlende Werte werden auf 0 geklemmt — Schulden zeigt der
 * Saldo, nicht die Stundensaeule.
 */
export function buildBarGeometry(
  punkte: Array<{ label: string; ist_stunden: number; soll_stunden: number }>,
  optionen: BalkenOptionen = {}
): BalkenGeometrie {
  const width = optionen.width ?? 640;
  const height = optionen.height ?? 220;
  const paddingTop = optionen.paddingTop ?? 12;
  const paddingBottom = optionen.paddingBottom ?? 36;
  const paddingX = optionen.paddingX ?? 12;
  const groupGap = optionen.groupGap ?? 14;
  const barGap = optionen.barGap ?? 2;
  const baseline = height - paddingBottom;
  const nutzhoehe = Math.max(baseline - paddingTop, 1);
  const anzahl = Math.max(punkte.length, 1);
  const gruppenBreite = Math.max(
    (width - paddingX * 2 - groupGap * (anzahl - 1)) / anzahl,
    2
  );
  const barBreite = Math.max((gruppenBreite - barGap) / 2, 1);

  const maxRoh = punkte.reduce(
    (max, p) => Math.max(max, p.ist_stunden || 0, p.soll_stunden || 0),
    0
  );
  const max = maxRoh > 0 ? maxRoh : 1;

  const bars: Balken[] = [];
  punkte.forEach((punkt, index) => {
    const gruppeX = paddingX + index * (gruppenBreite + groupGap);
    ([['soll', punkt.soll_stunden], ['ist', punkt.ist_stunden]] as const).forEach(
      ([art, wertRoh], innerIndex) => {
        const value = Math.max(Number(wertRoh) || 0, 0);
        const barHoehe = maxRoh > 0 ? (value / max) * nutzhoehe : 0;
        bars.push({
          label: punkt.label,
          value,
          art,
          x: gruppeX + innerIndex * (barBreite + barGap),
          y: baseline - barHoehe,
          width: barBreite,
          height: barHoehe,
          centerX: gruppeX + gruppenBreite / 2,
        });
      }
    );
  });

  return { bars, max, width, height, baseline };
}

/** Kuerzt Beschriftungen fuer schmale Viewports (KW 48 bleibt KW 48). */
export function kurzLabel(label: string): string {
  if (/^\d{4}-\d{2}-\d{2}$/.test(label)) {
    const [, monat, tag] = label.split('-');
    return `${tag}.${monat}.`;
  }
  return label;
}
