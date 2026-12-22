import { describe, expect, it } from 'vitest';
import { anzahlTage, pruefeZeitraum, verschiebeTag } from '../zeitraum';

describe('zeitraum', () => {
  it('zaehlt Kalendertage einschliesslich beider Enden, ohne Sommerzeit-Falle', () => {
    expect(anzahlTage('2026-03-01', '2026-03-01')).toBe(1);
    expect(anzahlTage('2026-03-01', '2026-03-31')).toBe(31);
    // Umstellung auf Sommerzeit am 29.03.2026: der Tag hat nur 23 Stunden
    expect(anzahlTage('2026-03-28', '2026-03-30')).toBe(3);
    expect(anzahlTage('2025-01-01', '2026-01-01')).toBe(366);
    expect(Number.isNaN(anzahlTage('', '2026-03-31'))).toBe(true);
  });

  it('meldet einen ungueltigen Zeitraum in Klartext, sonst null', () => {
    expect(pruefeZeitraum('2026-03-01', '2026-03-31', 366)).toBeNull();
    expect(pruefeZeitraum('2025-01-01', '2026-01-02', 366)).toBe(
      'Der Zeitraum umfasst 367 Tage, höchstens sind 366 Tage möglich.'
    );
    expect(pruefeZeitraum('2026-04-01', '2026-03-01', 366)).toBe(
      'Das Von-Datum liegt nach dem Bis-Datum.'
    );
    expect(pruefeZeitraum('', '2026-03-31', 366)).toBe('Von- und Bis-Datum angeben.');
  });

  it('prueft ohne Obergrenze nur die Reihenfolge (#120 Kollisionspruefung)', () => {
    expect(pruefeZeitraum('2026-12-14', '2026-12-14')).toBeNull();
    expect(pruefeZeitraum('2026-12-14', '2027-12-13')).toBeNull();
    expect(pruefeZeitraum('2026-12-22', '2026-12-14')).toBe(
      'Das Von-Datum liegt nach dem Bis-Datum.'
    );
    expect(pruefeZeitraum('', '2026-12-14')).toBe('Von- und Bis-Datum angeben.');
  });

  it('verschiebt einen Kalendertag ueber Monats- und Jahresgrenzen', () => {
    expect(verschiebeTag('2026-03-31', -30)).toBe('2026-03-01');
    expect(verschiebeTag('2026-12-16', -30)).toBe('2026-11-16');
    expect(verschiebeTag('2026-12-16', 30)).toBe('2027-01-15');
    expect(verschiebeTag('', 30)).toBe('');
  });
});
