import { describe, expect, it } from 'vitest';
import {
  getBewegungPlaceholder,
  validateKontoBewegungInput,
} from '../kontoBewegungValidation';

describe('validateKontoBewegungInput (#104)', () => {
  it('lehnt 0 und NaN ab', () => {
    expect(
      validateKontoBewegungInput({ vorgangsart: 'korrektur', betragNum: 0, kontoTyp: 'ueberstunden' })
    ).toMatch(/ungleich 0/);
    expect(
      validateKontoBewegungInput({ vorgangsart: 'auszahlung', betragNum: Number.NaN, kontoTyp: 'urlaub' })
    ).toMatch(/ungleich 0/);
  });

  it('erzwingt das Vorzeichen je Vorgangsart', () => {
    expect(
      validateKontoBewegungInput({ vorgangsart: 'auszahlung', betragNum: 5, kontoTyp: 'ueberstunden' })
    ).toMatch(/negativ/);
    expect(
      validateKontoBewegungInput({ vorgangsart: 'auszahlung', betragNum: -5, kontoTyp: 'ueberstunden', verfuegbarerSaldo: 10 })
    ).toBeNull();
    expect(
      validateKontoBewegungInput({ vorgangsart: 'verfall', betragNum: 2, kontoTyp: 'urlaub' })
    ).toMatch(/negativ/);
    expect(
      validateKontoBewegungInput({ vorgangsart: 'verfall', betragNum: -2, kontoTyp: 'urlaub' })
    ).toBeNull();
    expect(
      validateKontoBewegungInput({ vorgangsart: 'uebertrag', betragNum: -2, kontoTyp: 'urlaub' })
    ).toMatch(/positiv/);
    expect(
      validateKontoBewegungInput({ vorgangsart: 'uebertrag', betragNum: 2, kontoTyp: 'urlaub' })
    ).toBeNull();
    expect(
      validateKontoBewegungInput({ vorgangsart: 'korrektur', betragNum: 1.5, kontoTyp: 'urlaub' })
    ).toBeNull();
    expect(
      validateKontoBewegungInput({ vorgangsart: 'korrektur', betragNum: -1.5, kontoTyp: 'urlaub' })
    ).toBeNull();
  });

  it('begrenzt Auszahlung auf den verfuegbaren Saldo', () => {
    expect(
      validateKontoBewegungInput({
        vorgangsart: 'auszahlung',
        betragNum: -1000,
        kontoTyp: 'ueberstunden',
        verfuegbarerSaldo: 0,
      })
    ).toMatch(/überschreitet/);
    expect(
      validateKontoBewegungInput({
        vorgangsart: 'auszahlung',
        betragNum: -12.5,
        kontoTyp: 'ueberstunden',
        verfuegbarerSaldo: 10,
      })
    ).toMatch(/10,00 Std/);
    expect(
      validateKontoBewegungInput({
        vorgangsart: 'auszahlung',
        betragNum: -10,
        kontoTyp: 'ueberstunden',
        verfuegbarerSaldo: 10,
      })
    ).toBeNull();
  });

  it('lehnt Betraege ab, die auf 0,00 runden', () => {
    expect(
      validateKontoBewegungInput({ vorgangsart: 'korrektur', betragNum: 0.004, kontoTyp: 'ueberstunden' })
    ).toMatch(/ungleich 0/);
    expect(
      validateKontoBewegungInput({ vorgangsart: 'auszahlung', betragNum: -0.001, kontoTyp: 'urlaub' })
    ).toMatch(/ungleich 0/);
    // 0,005 rundet der Server zur geraden Zahl auf 0,00
    expect(
      validateKontoBewegungInput({ vorgangsart: 'korrektur', betragNum: 0.005, kontoTyp: 'urlaub' })
    ).toMatch(/ungleich 0/);
    for (const betrag of [0.01, 0.006, 0.015]) {
      expect(
        validateKontoBewegungInput({ vorgangsart: 'korrektur', betragNum: betrag, kontoTyp: 'ueberstunden' })
      ).toBeNull();
    }
  });

  it('liefert passende Platzhalter', () => {
    expect(getBewegungPlaceholder('auszahlung', 'ueberstunden')).toContain('-8,00');
    expect(getBewegungPlaceholder('uebertrag', 'urlaub')).toContain('+2,00');
    expect(getBewegungPlaceholder('verfall', 'urlaub')).toContain('-2,00');
  });
});
