/**
 * Zeilenbezogene ArbZG-Bestaetigung im Monatsabschluss (#63).
 * Verhindert, dass ein globales Boolean alle Mitarbeiter-/Monatszeilen freischaltet.
 */

export type ArbzgRowConfirmationMap = Record<string, boolean>;

export function arbzgZeilenKey(userId: string, monat: number): string {
  return `${userId}-${monat}`;
}

export function isArbzgZeileBestaetigt(
  map: ArbzgRowConfirmationMap,
  userId: string,
  monat: number,
): boolean {
  return Boolean(map[arbzgZeilenKey(userId, monat)]);
}

export function setArbzgZeileBestaetigt(
  map: ArbzgRowConfirmationMap,
  userId: string,
  monat: number,
  bestaetigt: boolean,
): ArbzgRowConfirmationMap {
  return {
    ...map,
    [arbzgZeilenKey(userId, monat)]: bestaetigt,
  };
}
