import { describe, it, expect } from 'vitest';
import { JAHR_MAX, JAHR_MIN, liesJahr } from '../useJahrFeld';

describe('liesJahr', () => {
  it('liest ein vollstaendiges Jahr im gueltigen Bereich', () => {
    expect(liesJahr(String(JAHR_MIN))).toBe(JAHR_MIN);
    expect(liesJahr('2026')).toBe(2026);
    expect(liesJahr(String(JAHR_MAX))).toBe(JAHR_MAX);
  });

  it('liest ein geleertes oder halb getipptes Feld nicht', () => {
    // '' meldet input[type=number] fuer ein geleertes Feld; der Rest sind Zwischenstaende beim Tippen
    for (const text of ['', '2', '20', '202', '20266']) expect(liesJahr(text)).toBeNull();
  });

  it('liest kein Jahr ausserhalb des Bereichs', () => {
    for (const text of ['0000', '1999', '2101', '9999']) expect(liesJahr(text)).toBeNull();
  });

  it('liest nur vier Ziffern', () => {
    for (const text of [' 2026', '2026 ', '2,026', '20.26', '2026.0', '-2026', '２026', '20a6']) {
      expect(liesJahr(text)).toBeNull();
    }
  });
});
