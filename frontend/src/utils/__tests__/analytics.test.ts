/**
 * Analytics-Formatierung und Balken-Geometrie (pur, ohne DOM).
 */
import { describe, expect, it } from 'vitest';
import {
  COMPLIANCE_LABEL,
  buildBarGeometry,
  formatSaldo,
  formatStunden,
  kurzLabel,
  saldoTendenz,
} from '../analytics';

describe('formatStunden', () => {
  it('formatiert mit Dezimalkomma und zwei Stellen', () => {
    expect(formatStunden(12.5)).toBe('12,50 Std');
    expect(formatStunden(0)).toBe('0,00 Std');
    expect(formatStunden(160.004)).toBe('160,00 Std');
  });

  it('faengt ungueltige Werte als 0 ab', () => {
    expect(formatStunden(Number.NaN)).toBe('0,00 Std');
  });
});

describe('formatSaldo', () => {
  it('zeigt Vorzeichen nur bei Plus', () => {
    expect(formatSaldo(2.5)).toBe('+2,50 Std');
    expect(formatSaldo(-4)).toBe('-4,00 Std');
    expect(formatSaldo(0)).toBe('0,00 Std');
  });

  it('klassifiziert die Tendenz', () => {
    expect(saldoTendenz(0.01)).toBe('positiv');
    expect(saldoTendenz(-0.01)).toBe('negativ');
    expect(saldoTendenz(0)).toBe('neutral');
  });
});

describe('buildBarGeometry', () => {
  const punkte = [
    { label: 'KW 47', ist_stunden: 40, soll_stunden: 32 },
    { label: 'KW 48', ist_stunden: 0, soll_stunden: 16 },
  ];

  it('erzeugt je Punkt zwei Balken (Soll/Ist)', () => {
    const { bars } = buildBarGeometry(punkte);
    expect(bars).toHaveLength(4);
    expect(bars.map((b) => b.art)).toEqual(['soll', 'ist', 'soll', 'ist']);
  });

  it('skaliert den groessten Wert auf die volle Hoehe', () => {
    const { bars, max, baseline } = buildBarGeometry(punkte, {
      width: 400,
      height: 200,
      paddingTop: 10,
      paddingBottom: 30,
    });
    const groesster = bars.find((b) => b.value === 40);

    expect(max).toBe(40);
    expect(groesster?.height).toBeCloseTo(baseline - 10, 5);
    expect(groesster?.y).toBeCloseTo(10, 5);
  });

  it('klemmt negative Werte auf 0 und behandelt leere Serien', () => {
    const negativ = buildBarGeometry([
      { label: 'A', ist_stunden: -5, soll_stunden: 0 },
    ]);
    expect(negativ.bars.every((b) => b.value === 0 && b.height === 0)).toBe(true);
    expect(negativ.max).toBe(1);

    const leer = buildBarGeometry([]);
    expect(leer.bars).toEqual([]);
    expect(leer.max).toBe(1);
  });

  it('haelt Balken innerhalb der Zeichenflaeche und gruppiert sie', () => {
    const { bars, width} = buildBarGeometry(punkte, { width: 400, height: 200 });
    bars.forEach((b) => {
      expect(b.x).toBeGreaterThanOrEqual(0);
      expect(b.x + b.width).toBeLessThanOrEqual(width);
    });
    // Soll und Ist derselben Gruppe teilen den Mittelpunkt
    expect(bars[0].centerX).toBeCloseTo(bars[1].centerX, 5);
    expect(bars[2].centerX).toBeCloseTo(bars[3].centerX, 5);
    // ... aber nicht den der naechsten Gruppe
    expect(bars[0].centerX).toBeLessThan(bars[2].centerX);
  });
});

describe('kurzLabel', () => {
  it('kuerzt ISO-Daten, laesst KW-Labels stehen', () => {
    expect(kurzLabel('2026-11-23')).toBe('23.11.');
    expect(kurzLabel('KW 48')).toBe('KW 48');
  });
});

it('kennt alle Compliance-Zustaende', () => {
  expect(Object.keys(COMPLIANCE_LABEL).sort()).toEqual(
    ['gelb', 'gruen', 'keine_daten', 'rot'].sort()
  );
});
