import { describe, expect, it } from 'vitest';
import { validateUrlaubskontoInput } from '../urlaubskontoUtils';

const basis = {
  userId: 'u-1',
  anspruchStr: '30',
  uebertragStr: '0',
  vertreterId: '',
  eintrittsdatum: '',
  austrittsdatum: '',
};

const ANSPRUCH_SCHRITT = 'Jahresanspruch muss in halben Tagen angegeben werden (z. B. 28 oder 28,5).';
const UEBERTRAG_SCHRITT = 'Übertrag muss in halben Tagen angegeben werden (z. B. 4 oder 4,5).';

describe('Urlaubskonto #226: halbe Tage sind die kleinste Einheit', () => {
  it.each(['30.25', '30,25', '0.75', '0.3', '28.1', '0.05', '28.5000000001'])(
    'lehnt den Anspruch %s vor dem Senden ab',
    (anspruchStr) => {
      expect(validateUrlaubskontoInput({ ...basis, anspruchStr })).toEqual({
        ok: false,
        error: ANSPRUCH_SCHRITT,
      });
    },
  );

  it.each(['0.75', '0,25', '0.1', '3.3', '0.5000000001'])(
    'lehnt den Übertrag %s vor dem Senden ab',
    (uebertragStr) => {
      expect(validateUrlaubskontoInput({ ...basis, uebertragStr })).toEqual({
        ok: false,
        error: UEBERTRAG_SCHRITT,
      });
    },
  );

  it('prüft den Schritt auch am Pflicht-Übertrag der Bearbeitung', () => {
    expect(
      validateUrlaubskontoInput({ ...basis, uebertragStr: '2.25', uebertragRequired: true }),
    ).toEqual({ ok: false, error: UEBERTRAG_SCHRITT });
  });

  it.each([
    ['30', 30],
    ['28,5', 28.5],
    ['28.50', 28.5],
    ['0,5', 0.5],
    ['365', 365],
    ['0', 0],
  ])('lässt ganze und halbe Tage durch: %s', (anspruchStr, erwartet) => {
    expect(validateUrlaubskontoInput({ ...basis, anspruchStr })).toMatchObject({
      ok: true,
      values: { jahresanspruch_tage: erwartet },
    });
  });

  it('meldet zuerst den Wertebereich, dann den Schritt', () => {
    expect(validateUrlaubskontoInput({ ...basis, anspruchStr: '366.25' })).toEqual({
      ok: false,
      error: 'Jahresanspruch muss zwischen 0 und 365 Tagen liegen.',
    });
  });
});
