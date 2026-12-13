/**
 * Umfang der Team-Matrix (MS 11).
 *
 * Das Backend filtert die Matrix ueber `kolonne_id`; ein Filter auf einen
 * einzelnen Mitarbeiter existiert nicht. Der Scope bietet deshalb genau zwei
 * Auswahl: alle Mitarbeiter oder eine Kolonne.
 */

export type MatrixScope = { art: 'alle' } | { art: 'kolonne'; kolonneId: string };

/** Der Scope entscheidet ueber den kolonne_id-Filter der Matrix. */
export function scopeKolonneId(scope: MatrixScope): string | undefined {
  return scope.art === 'kolonne' ? scope.kolonneId : undefined;
}

export interface ScopeOption {
  /** Wert der Auswahl (bei art 'kolonne' die Kolonnen-ID). */
  id: string;
  label: string;
  /** Anzahl der Mitarbeiter in der Kolonne. */
  anzahl: number;
}

/**
 * Auswahloptionen aus der Mitarbeiterliste: alle Mitarbeiter plus je
 * Kolonne mit mindestens einem Mitarbeiter. Die Kolonnen-ID wird als
 * Wert durchgereicht, damit die Matrix serverseitig filtert.
 *
 * Kolonnennamen kommen optional dazu (GET /kolonnen); ohne sie bleibt die
 * Kolonne ueber ihre Mitarbeiterzahl benannt.
 */
export function scopeOptionen(
  mitarbeiter: { name: string; kolonne_id?: string | null }[],
  kolonnen: { id: string; name: string }[] = []
): ScopeOption[] {
  const proKolonne = new Map<string, number>();
  mitarbeiter.forEach((person) => {
    if (!person.kolonne_id) return;
    proKolonne.set(person.kolonne_id, (proKolonne.get(person.kolonne_id) ?? 0) + 1);
  });

  const namen = new Map(kolonnen.map((kolonne) => [kolonne.id, kolonne.name]));
  const optionen: ScopeOption[] = [
    { id: '', label: 'Alle Mitarbeiter', anzahl: mitarbeiter.length },
  ];
  proKolonne.forEach((anzahl, kolonneId) => {
    const name = namen.get(kolonneId);
    optionen.push({
      id: kolonneId,
      label: name
        ? `Kolonne: ${name} (${anzahl})`
        : `Kolonne (${anzahl} Mitarbeiter)`,
      anzahl,
    });
  });
  return optionen;
}
