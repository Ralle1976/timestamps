/**
 * Umfang der Team-Matrix (MS 11).
 *
 * Das Backend filtert die Matrix ueber `kolonne_id`; ein Filter auf einen
 * einzelnen Mitarbeiter existiert nicht. Der Scope bietet deshalb genau zwei
 * Auswahl: alle Mitarbeiter oder eine Kolonne.
 */

import type { TeamMatrix as TeamMatrixTyp } from '../../types';

export type MatrixScope = { art: 'alle' } | { art: 'kolonne'; kolonneId: string };

/** Der Scope entscheidet ueber den kolonne_id-Filter der Matrix. */
export function scopeKolonneId(scope: MatrixScope): string | undefined {
  return scope.art === 'kolonne' ? scope.kolonneId : undefined;
}

export interface TeamMatrixFilter {
  /** '' = alle, '__ohne__' = ohne Kolonne, sonst kolonne_id */
  kolonneFilter: string;
  abteilungFilter: string;
  mitarbeiterId: string;
  suchtext: string;
}

export const LEERER_MATRIX_FILTER: TeamMatrixFilter = {
  kolonneFilter: '',
  abteilungFilter: '',
  mitarbeiterId: '',
  suchtext: '',
};

export interface MitarbeiterMetaInfo {
  id: string;
  name: string;
  kolonne_id?: string | null;
  abteilung?: string | null;
}

export function hatAktivenMatrixFilter(filter: TeamMatrixFilter): boolean {
  return Boolean(
    filter.kolonneFilter ||
      filter.abteilungFilter ||
      filter.mitarbeiterId ||
      filter.suchtext.trim(),
  );
}

export function filterTeamMatrix(
  matrix: TeamMatrixTyp,
  filter: TeamMatrixFilter,
  metaById?: ReadonlyMap<string, MitarbeiterMetaInfo>,
): TeamMatrixTyp {
  const query = filter.suchtext.trim().toLowerCase();
  const filtered = matrix.mitarbeiter.filter((person) => {
    if (filter.kolonneFilter === '__ohne__') {
      if (person.kolonne_id) return false;
    } else if (filter.kolonneFilter) {
      if (person.kolonne_id !== filter.kolonneFilter) return false;
    }

    if (filter.abteilungFilter) {
      const abt = metaById?.get(person.id)?.abteilung ?? '';
      if (abt !== filter.abteilungFilter) return false;
    }

    if (filter.mitarbeiterId && person.id !== filter.mitarbeiterId) {
      return false;
    }

    if (query) {
      const haystack = `${person.name} ${person.kolonne_name ?? ''}`.toLowerCase();
      if (!haystack.includes(query)) return false;
    }
    return true;
  });

  if (filtered.length === matrix.mitarbeiter.length) return matrix;
  return { ...matrix, mitarbeiter: filtered };
}

export function collectMatrixFilterOptions(
  matrix: TeamMatrixTyp | null,
  metaById?: ReadonlyMap<string, MitarbeiterMetaInfo>,
): {
  kolonnen: { id: string; name: string }[];
  abteilungen: string[];
  mitarbeiter: { id: string; name: string; kolonne_name?: string | null }[];
  ohneKolonneCount: number;
} {
  if (!matrix) {
    return { kolonnen: [], abteilungen: [], mitarbeiter: [], ohneKolonneCount: 0 };
  }
  const kolonnenMap = new Map<string, string>();
  const abteilungenSet = new Set<string>();
  let ohneKolonneCount = 0;

  for (const m of matrix.mitarbeiter) {
    if (m.kolonne_id) {
      kolonnenMap.set(m.kolonne_id, m.kolonne_name ?? m.kolonne_id);
    } else {
      ohneKolonneCount += 1;
    }
    const abt = metaById?.get(m.id)?.abteilung;
    if (abt) abteilungenSet.add(abt);
  }

  return {
    kolonnen: Array.from(kolonnenMap.entries())
      .map(([id, name]) => ({ id, name }))
      .sort((a, b) => a.name.localeCompare(b.name, 'de')),
    abteilungen: Array.from(abteilungenSet).sort((a, b) => a.localeCompare(b, 'de')),
    mitarbeiter: matrix.mitarbeiter.map((m) => ({
      id: m.id,
      name: m.name,
      kolonne_name: m.kolonne_name,
    })),
    ohneKolonneCount,
  };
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
