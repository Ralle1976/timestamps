/**
 * Daten für urlaubskonto-rueckmeldung-issue220.spec.ts (#220): eine lange
 * Liste – das Konto des Admins und zwölf Kolonnen – damit das Anlageformular
 * weit unten steht, und mit Nina und Tom zwei Mitarbeiter ohne Konto. Die
 * Konten entstehen mit `zeile` aus der #223-Familie; die Regeln der Stände
 * sind dort nicht abgebildet.
 */
import { ALEX, NINA, TOM } from './urlaubskonto-fenster-issue117-daten';
import { LAUFEND } from './urlaubskonto-vorjahr-issue225-daten';
import { ALEX_LAUFEND_ID, zeile, type Zeile } from './urlaubskonto-speichern-issue223-daten';

type Person = Record<string, unknown>;

/** Zwölf Kollegen mit Konto; ihre Konten heißen `konto-k-01` bis `konto-k-12`. */
export const KOLONNE: Person[] = Array.from({ length: 12 }, (_, i) => ({
  id: `k-${String(i + 1).padStart(2, '0')}`,
  name: `Kolonne ${String(i + 1).padStart(2, '0')}`,
}));

export const KONTEN_GESAMT = 13;
export const KONTO_K12 = 'konto-k-12';

/** Die Mitarbeiter, die die Seite kennt: zwei ohne Konto, die Kolonnen, der Admin. */
export const PERSONEN: Person[] = [NINA, TOM, ...KOLONNE, ALEX];

/** Anfangsbestand: das Konto des Admins und die zwölf Kolonnen im laufenden Jahr. */
export function kontenLang(): Map<number, Zeile[]> {
  return new Map([
    [
      LAUFEND,
      [
        zeile(ALEX_LAUFEND_ID, ALEX, LAUFEND, 30, 0, 0),
        ...KOLONNE.map((who) => zeile(`konto-${String(who.id)}`, who, LAUFEND, 30, 0, 0)),
      ],
    ],
  ]);
}
