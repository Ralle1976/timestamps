import type { KolonneMember, KolonneResponse } from '../types';
import type {
  PlanResponse,
  SchichtDefinition,
  SchichtGruppe,
  SchichtZyklus,
} from '../services/schichtplanService';
import type { MitarbeiterSummary } from '../services/mitarbeiterService';

export interface SchichtplanPerson {
  id: string;
  name: string;
}

export interface SchichtplanLoadInput {
  von: string;
  bis: string;
  isAdmin: boolean;
  force?: boolean;
}

export interface SchichtplanLoadResult {
  plan: PlanResponse;
  definitionen: SchichtDefinition[];
  zyklen: SchichtZyklus[];
  gruppen: SchichtGruppe[];
  kolonnen: SchichtplanPerson[];
  mitarbeiter: SchichtplanPerson[];
  mitarbeiterOhneKolonne: SchichtplanPerson[];
}

export interface SchichtplanLoaderDeps {
  getPlan: (von: string, bis: string) => Promise<PlanResponse>;
  getDefinitionen: () => Promise<SchichtDefinition[]>;
  getZyklen: () => Promise<SchichtZyklus[]>;
  getGruppen: () => Promise<SchichtGruppe[]>;
  getActiveTeams: () => Promise<KolonneResponse[]>;
  getTeamMembers: (teamId: string) => Promise<KolonneMember[]>;
  getMitarbeiterListe: (nurAktive?: boolean) => Promise<MitarbeiterSummary[]>;
}

interface StammdatenSnapshot {
  isAdmin: boolean;
  definitionen: SchichtDefinition[];
  zyklen: SchichtZyklus[];
  gruppen: SchichtGruppe[];
  kolonnen: SchichtplanPerson[];
  mitarbeiter: SchichtplanPerson[];
  mitarbeiterOhneKolonne: SchichtplanPerson[];
}

/**
 * Laedt die Mitglieder aller eindeutigen Teams parallel per Promise.all
 * statt in einer seriellen for-await-Schleife (#62) und dedupliziert Personen-IDs.
 */
export async function ladeTeamMitgliederParallel(
  teams: Pick<KolonneResponse, 'id'>[],
  fetchTeamMembers: (teamId: string) => Promise<KolonneMember[]>,
): Promise<SchichtplanPerson[]> {
  const uniqueTeamIds = Array.from(new Set(teams.map((t) => t.id).filter(Boolean)));
  if (uniqueTeamIds.length === 0) return [];

  const gruppenListen = await Promise.all(
    uniqueTeamIds.map((teamId) => fetchTeamMembers(teamId).catch(() => [] as KolonneMember[])),
  );

  const byId = new Map<string, SchichtplanPerson>();
  for (const mitglieder of gruppenListen) {
    for (const m of mitglieder) {
      const id = m.mitarbeiter_id ?? m.id;
      if (id && !byId.has(id)) {
        byId.set(id, { id, name: m.name ?? id.slice(0, 8) });
      }
    }
  }
  return Array.from(byId.values());
}

/**
 * Request-Guard & Deduplizierung fuer SchichtplanPage (#62):
 * - Teilt identische In-Flight-Anfragen (z. B. StrictMode-Double-Mount).
 * - Laedt Stammdaten + Team-Mitglieder parallel und cacht sie ueber reine Zeitraumwechsel
 *   hinweg, solange kein `force: true` (Speichern/Stammdaten-Update) angefordert wird.
 * - Verwirft veraltete Antworten bei schnellem Zeitraumwechsel anhand monotoner Request-Seq.
 */
export function createSchichtplanLoader(deps: SchichtplanLoaderDeps) {
  let latestSeq = 0;
  let cachedStammdaten: StammdatenSnapshot | null = null;
  let inFlightKey: string | null = null;
  let inFlightPromise: Promise<SchichtplanLoadResult> | null = null;
  let inFlightStammdaten: Promise<StammdatenSnapshot> | null = null;
  let inFlightStammdatenAdmin: boolean | null = null;

  async function ladeStammdaten(isAdmin: boolean, force: boolean): Promise<StammdatenSnapshot> {
    if (!force && cachedStammdaten && cachedStammdaten.isAdmin === isAdmin) {
      return cachedStammdaten;
    }
    if (!force && inFlightStammdaten && inFlightStammdatenAdmin === isAdmin) {
      return inFlightStammdaten;
    }

    const promise = (async (): Promise<StammdatenSnapshot> => {
      const [definitionen, zyklen, gruppen, teams, alleMitarbeiter] = await Promise.all([
        deps.getDefinitionen(),
        deps.getZyklen(),
        deps.getGruppen(),
        deps.getActiveTeams(),
        isAdmin ? deps.getMitarbeiterListe(false).catch(() => []) : Promise.resolve([]),
      ]);

      const kolonnen = teams.map((t) => ({ id: t.id, name: t.name }));
      const mitarbeiter = await ladeTeamMitgliederParallel(teams, deps.getTeamMembers);
      const teamMemberIds = new Set(mitarbeiter.map((m) => m.id));
      const mitarbeiterOhneKolonne = isAdmin
        ? alleMitarbeiter
            .filter((emp) => !emp.kolonne_id && !teamMemberIds.has(emp.id))
            .map((emp) => ({ id: emp.id, name: emp.name }))
        : [];

      const snapshot: StammdatenSnapshot = {
        isAdmin,
        definitionen,
        zyklen,
        gruppen,
        kolonnen,
        mitarbeiter,
        mitarbeiterOhneKolonne,
      };
      cachedStammdaten = snapshot;
      return snapshot;
    })().finally(() => {
      if (inFlightStammdaten === promise) {
        inFlightStammdaten = null;
        inFlightStammdatenAdmin = null;
      }
    });

    inFlightStammdaten = promise;
    inFlightStammdatenAdmin = isAdmin;
    return promise;
  }

  return {
    async load(
      input: SchichtplanLoadInput,
    ): Promise<{ stale: boolean; data: SchichtplanLoadResult }> {
      const force = Boolean(input.force);
      const key = `${input.von}|${input.bis}|${input.isAdmin ? '1' : '0'}`;

      if (!force && inFlightKey === key && inFlightPromise) {
        const mySeq = latestSeq;
        const data = await inFlightPromise;
        return { stale: mySeq !== latestSeq, data };
      }

      const mySeq = ++latestSeq;
      const promise = (async (): Promise<SchichtplanLoadResult> => {
        const [plan, stammdaten] = await Promise.all([
          deps.getPlan(input.von, input.bis),
          ladeStammdaten(input.isAdmin, force),
        ]);
        return {
          plan,
          definitionen: stammdaten.definitionen,
          zyklen: stammdaten.zyklen,
          gruppen: stammdaten.gruppen,
          kolonnen: stammdaten.kolonnen,
          mitarbeiter: stammdaten.mitarbeiter,
          mitarbeiterOhneKolonne: stammdaten.mitarbeiterOhneKolonne,
        };
      })().finally(() => {
        if (inFlightPromise === promise) {
          inFlightKey = null;
          inFlightPromise = null;
        }
      });

      inFlightKey = key;
      inFlightPromise = promise;

      const data = await promise;
      return { stale: mySeq !== latestSeq, data };
    },
    invalidateStammdaten() {
      cachedStammdaten = null;
    },
  };
}
