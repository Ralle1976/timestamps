import { describe, it, expect } from 'vitest';
import { detailToMessage } from '../api';

const eintrag = (type: string, msg: string, loc: unknown[] = ['query', 'jahr']) => ({ type, loc, msg });

describe('detailToMessage: Pydantic-Standardtexte auf Deutsch (#122)', () => {
  // Standardtexte von Pydantic 2.12.4, wie FastAPI sie in 422-Antworten ausgibt
  it.each([
    ['greater_than_equal', 'Input should be greater than or equal to 2000', '„jahr“ muss mindestens 2000 sein'],
    ['greater_than', 'Input should be greater than 0', '„jahr“ muss größer als 0 sein'],
    ['less_than_equal', 'Input should be less than or equal to 2100', '„jahr“ muss höchstens 2100 sein'],
    ['less_than', 'Input should be less than 10', '„jahr“ muss kleiner als 10 sein'],
    ['int_parsing', 'Input should be a valid integer, unable to parse string as an integer', '„jahr“ muss eine ganze Zahl sein'],
    ['int_type', 'Input should be a valid integer', '„jahr“ muss eine ganze Zahl sein'],
    [
      'int_from_float',
      'Input should be a valid integer, got a number with a fractional part',
      '„jahr“ muss eine ganze Zahl sein',
    ],
    ['float_parsing', 'Input should be a valid number, unable to parse string as a number', '„jahr“ muss eine Zahl sein'],
    ['float_type', 'Input should be a valid number', '„jahr“ muss eine Zahl sein'],
    ['string_type', 'Input should be a valid string', '„jahr“ muss ein Text sein'],
    ['missing', 'Field required', '„jahr“ ist erforderlich'],
    ['string_too_short', 'String should have at least 5 characters', '„jahr“ muss mindestens 5 Zeichen lang sein'],
    ['string_too_long', 'String should have at most 20 characters', '„jahr“ darf höchstens 20 Zeichen lang sein'],
  ])('übersetzt %s', (type, msg, erwartet) => {
    expect(detailToMessage([eintrag(type, msg)])).toBe(erwartet);
  });

  it('laesst Texte unveraendert, die das Backend selbst gesetzt hat', () => {
    const detail = [
      eintrag('date_parse', 'Datum im Format JJJJ-MM-TT erwartet', ['query', 'von_datum']),
      eintrag('missing', 'Feld fehlt', ['body', 'jahr']),
    ];
    expect(detailToMessage(detail)).toBe('Datum im Format JJJJ-MM-TT erwartet; Feld fehlt');
  });

  it('nimmt das benannte Feld aus verschachtelten loc-Angaben', () => {
    const detail = [
      eintrag('less_than_equal', 'Input should be less than or equal to 365', ['body', 'jahresanspruch_tage']),
      eintrag('string_type', 'Input should be a valid string', ['body', 'zeilen', 0, 'name']),
      eintrag('missing', 'Field required', ['body']),
    ];
    expect(detailToMessage(detail)).toBe(
      '„jahresanspruch_tage“ muss höchstens 365 sein; „name“ muss ein Text sein; „Eingabe“ ist erforderlich'
    );
  });

  // der type kommt vom Server; Namen aus dem Object-Prototyp dürfen keine Übersetzung treffen
  it.each(['toString', 'constructor', '__proto__'])('laesst einen unbekannten type %s unveraendert', (type) => {
    expect(detailToMessage([eintrag(type, 'Etwas anderes')])).toBe('Etwas anderes');
  });

  it('nimmt den Praefix von Pydantic vor einem Backend-Text ab (#226)', () => {
    const detail = [
      eintrag(
        'value_error',
        'Value error, jahresanspruch_tage muss in halben Tagen angegeben werden (z. B. 28 oder 28,5)',
        ['body', 'jahresanspruch_tage'],
      ),
    ];
    expect(detailToMessage(detail)).toBe(
      'jahresanspruch_tage muss in halben Tagen angegeben werden (z. B. 28 oder 28,5)',
    );
  });
});
