import { describe, expect, it } from 'vitest';
import { toApiDecimal } from './saetzeShared';

describe('toApiDecimal', () => {
  it('behält Punkt-Dezimalzahlen unverändert bei ("12.50" -> "12.50")', () => {
    expect(toApiDecimal('12.50')).toBe('12.50');
    expect(toApiDecimal('13.9')).toBe('13.90');
    expect(toApiDecimal('0.75')).toBe('0.75');
  });

  it('wandelt deutsche Komma- und Tausender-Eingaben korrekt um', () => {
    expect(toApiDecimal('12,50')).toBe('12.50');
    expect(toApiDecimal('1.234,50')).toBe('1234.50');
    expect(toApiDecimal('1,234.50')).toBe('1234.50');
    expect(toApiDecimal('1.234.567')).toBe('1234567.00');
  });

  it('lehnt leere oder ungültige Eingaben als null ab', () => {
    expect(toApiDecimal('')).toBeNull();
    expect(toApiDecimal('   ')).toBeNull();
    expect(toApiDecimal('abc')).toBeNull();
    expect(toApiDecimal('12,5,0')).toBeNull();
    expect(toApiDecimal('12.5.0')).toBeNull();
    expect(toApiDecimal('12px')).toBeNull();
  });
});
