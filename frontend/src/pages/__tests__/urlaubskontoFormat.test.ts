import { describe, it, expect } from 'vitest';
import { formatDate } from '../../utils/dateFormat';
import { fehlzeitStyleFuer } from '../../utils/fehlzeiten';
import { formatNumberDe } from '../../utils/numberFormat';
import { fmtDeTage, parseSafeNum, verbleibendTon } from '../urlaubskontoUtils';

// Regression #125: Die Urlaubskonto-Seite zeigte Punkt statt Komma, ISO-Daten
// und negative Reste in Grün.

describe('formatNumberDe', () => {
  it('setzt ein Komma statt Punkt', () => {
    expect(formatNumberDe(28)).toBe('28,0');
    expect(formatNumberDe(0.5)).toBe('0,5');
    expect(formatNumberDe(-0.5)).toBe('-0,5');
    expect(formatNumberDe(1.25, 2)).toBe('1,25');
  });

  it('zeigt nie NaN, Infinity oder -0', () => {
    expect(formatNumberDe(NaN)).toBe('0,0');
    expect(formatNumberDe(Infinity)).toBe('0,0');
    expect(formatNumberDe(-0)).toBe('0,0');
  });
});

describe('fmtDeTage', () => {
  it('nutzt Komma und das Vorzeichen aus dem Wert', () => {
    expect(fmtDeTage(28)).toBe('28,0 Tage');
    expect(fmtDeTage(-0.5)).toBe('-0,5 Tage');
    expect(fmtDeTage('12.5')).toBe('12,5 Tage');
  });

  it('setzt bei signed ein explizites Plus bzw. Minus', () => {
    expect(fmtDeTage(2, true)).toBe('+2,0 Tage');
    expect(fmtDeTage(-1, true)).toBe('-1,0 Tage');
  });

  it('fällt bei fehlenden oder ungültigen Werten auf 0 zurück', () => {
    expect(fmtDeTage(NaN)).toBe('0,0 Tage');
    expect(fmtDeTage(null)).toBe('0,0 Tage');
    expect(parseSafeNum(undefined)).toBe(0);
    expect(parseSafeNum('abc')).toBe(0);
  });
});

describe('verbleibendTon', () => {
  it('färbt einen negativen Rest rot statt grün', () => {
    expect(verbleibendTon(-0.5)).toBe('text-danger-600');
    expect(verbleibendTon('-2')).toBe('text-danger-600');
  });

  it('ist neutral bei 0 und grün nur bei positivem Rest', () => {
    expect(verbleibendTon(0)).toBe('text-ink');
    expect(verbleibendTon(null)).toBe('text-ink');
    expect(verbleibendTon(12.5)).toBe('text-success-600');
  });
});

describe('Datum und Typ auf der Urlaubskonto-Seite', () => {
  it('formatiert Verfalls- und Zeitraumdaten im deutschen Format', () => {
    expect(formatDate('2027-03-31')).toBe('31.03.2027');
    expect(formatDate(null)).toBe('—');
  });

  it('zeigt statt des API-Typs das lesbare Label', () => {
    expect(fehlzeitStyleFuer('urlaub').label).toBe('Urlaub');
    expect(fehlzeitStyleFuer('fza').label).toBe('Überstundenabbau');
    expect(fehlzeitStyleFuer('sonderurlaub').label).toBe('Sonstige Fehlzeit');
  });
});
