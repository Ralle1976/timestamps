/**
 * Die Passwort-Richtlinie (docs/compliance/anhaenge/datenschutz_massnahmen.md),
 * wie das Backend sie prüft (backend/app/core/passwort_regel.py): 8 bis 128
 * Zeichen, mit Buchstaben und Zahlen. Die Formulare prüfen vor dem Senden,
 * damit die Meldung im Formular steht statt als 422 vom Server.
 */
export const PASSWORT_MIN_LAENGE = 8;
const PASSWORT_MAX_LAENGE = 128;

export const PASSWORT_REGEL_HINWEIS = `Mindestens ${PASSWORT_MIN_LAENGE} Zeichen, mit Buchstaben und Zahlen.`;

// Python zählt isalpha()/isdecimal(): in JavaScript sind das die Kategorien L und Nd
const BUCHSTABE = /\p{L}/u;
const ZAHL = /\p{Nd}/u;

export function passwortFehler(passwort: string): string | null {
  if (passwort.length < PASSWORT_MIN_LAENGE) {
    return `Das Passwort muss mindestens ${PASSWORT_MIN_LAENGE} Zeichen lang sein`;
  }
  if (passwort.length > PASSWORT_MAX_LAENGE) {
    return `Das Passwort darf höchstens ${PASSWORT_MAX_LAENGE} Zeichen lang sein`;
  }
  const zeichen = Array.from(passwort);
  const hatBuchstaben = zeichen.some((z) => BUCHSTABE.test(z));
  const hatZahlen = zeichen.some((z) => ZAHL.test(z));
  return hatBuchstaben && hatZahlen ? null : 'Das Passwort muss Buchstaben und Zahlen enthalten';
}
