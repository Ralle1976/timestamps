import { describe, expect, it } from 'vitest';
import { PASSWORT_REGEL_HINWEIS, passwortFehler } from '../passwortRegel';

describe('passwortFehler (Passwort-Richtlinie, #302)', () => {
  it('erzwingt die Länge von 8 bis 128 Zeichen', () => {
    expect(passwortFehler('')).toMatch(/mindestens 8 Zeichen/);
    expect(passwortFehler('Kurz123')).toMatch(/mindestens 8 Zeichen/);
    expect(passwortFehler('a1'.repeat(65))).toMatch(/höchstens 128 Zeichen/);
  });

  it('verlangt Buchstaben und Zahlen - dieselben Fälle wie das Backend', () => {
    // the four the backend refuses (tests/unit/test_password_reset.py)
    for (const passwort of ['12345678', 'password', 'NoDigits!?', '12 34 56 78']) {
      expect(passwortFehler(passwort)).toBe('Das Passwort muss Buchstaben und Zahlen enthalten');
    }
    expect(passwortFehler('Rohde2026')).toBeNull();
    expect(passwortFehler('mit-arbeiter_2026')).toBeNull();
  });

  it('zählt wie Python: Unicode-Buchstaben und -Ziffern', () => {
    expect(passwortFehler('Ärger2026')).toBeNull();
    expect(passwortFehler('ＡＢＣ１２３４５')).toBeNull(); // fullwidth letters and digits
    // Arabic-Indic digits count as numbers - eight of them, no letter
    expect(passwortFehler('٣٤٥٦٧٨٩٠')).toMatch(/Buchstaben und Zahlen/);
  });

  it('nennt die Regel im Hinweistext', () => {
    expect(PASSWORT_REGEL_HINWEIS).toBe('Mindestens 8 Zeichen, mit Buchstaben und Zahlen.');
  });
});
