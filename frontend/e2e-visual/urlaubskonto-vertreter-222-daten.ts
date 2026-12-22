/**
 * Answers of the real backend for urlaubskonto-vertreter-222.spec.ts (#222):
 * a transcript (18 Dec 2026, the workflow over the real routes against a
 * private test database, kept in
 * docs/qa/urlaubskonto-vertreter-ausgeschieden-222/job-mxt74nzs-f28d38/results/
 * live-api-mitschnitt.json) with made-up names and addresses.
 *
 * Scenario: the admin created Nina's account with Ben as deputy, then Ben left
 * the company through the employee master. /kalender/mitarbeiter lists active
 * employees only and no longer carries him – the cause of the issue. Tom is
 * the second choice. No account has taken a day.
 */
import { ADMIN, NINA_ID } from './urlaubskonto-fenster-issue117-daten';

export const LAUFEND = 2026;
export const VERFALL = '2027-03-31';
export const BEN_ID = '11111111-1111-1111-1111-111111111111';
export const TOM_ID = '7c2a9e51-3d04-4b8f-9a16-5e2f8d3b0c47';
export const NINA_KONTO_ID = 'dee05302-0e0e-4879-af93-04f71c5c21a0';

const TENANT = '87654321-4321-4321-4321-210987654321';

/** The selectable employees, as /kalender/mitarbeiter answers: without Ben. */
export const WAHL = [
  { id: ADMIN.id as string, name: 'Alex Admin', kolonne_id: null },
  { id: NINA_ID, name: 'Nina Neu', kolonne_id: null },
  { id: TOM_ID, name: 'Tom Teilzeit', kolonne_id: null },
];

export interface Zeile {
  konto: Record<string, unknown>;
  stand: Record<string, unknown>;
}

/** Deputy of an account: id, name and whether he is still with the company. */
type Vertreter = [string, string, boolean] | null;

/** Account row with its balance, as the API returns it; `geaendert` after a change only. */
function zeile(
  id: string,
  userId: string,
  mitarbeiterName: string,
  jahresanspruch: number,
  vertreter: Vertreter,
  erstellt: string,
  geaendert = erstellt,
): Zeile {
  return {
    konto: {
      tenant_id: TENANT,
      created_at: erstellt,
      updated_at: geaendert,
      id,
      user_id: userId,
      mitarbeiter_name: mitarbeiterName,
      personalnummer: null,
      mitarbeiter_aktiv: true,
      vertreter_id: vertreter?.[0] ?? null,
      vertreter_name: vertreter?.[1] ?? null,
      vertreter_aktiv: vertreter?.[2] ?? null,
      jahr: LAUFEND,
      jahresanspruch_tage: jahresanspruch,
      uebertrag_tage: 0,
      eintrittsdatum: null,
      austrittsdatum: null,
      verfallen_am: VERFALL,
      verreichte_tage_snapshot: null,
      notiz: null,
    },
    stand: {
      jahr: LAUFEND,
      jahresanspruch_tage: jahresanspruch,
      anspruch_anteilig_tage: jahresanspruch,
      uebertrag_tage: 0,
      uebertrag_verfallen: false,
      verfallen_am: VERFALL,
      verbraucht_tage: 0,
      bewegungen_tage: 0,
      verbleibend_tage: jahresanspruch,
      gesamtkontingent_tage: jahresanspruch,
    },
  };
}

const NINA_ERSTELLT = '2026-12-18T16:02:23.213506Z';

export const ALEX_KONTO = zeile(
  '5cd02c2c-2cfa-4ac8-b08f-57eddc32ed5c',
  ADMIN.id as string,
  'Alex Admin',
  30,
  [NINA_ID, 'Nina Neu', true],
  '2026-12-18T16:02:23.339961Z',
);
/** Ben after his exit: still the deputy, named with his status. */
export const NINA_MIT_BEN = zeile(NINA_KONTO_ID, NINA_ID, 'Nina Neu', 20, [BEN_ID, 'Ben Bande', false], NINA_ERSTELLT);
export const NINA_MIT_TOM = zeile(
  NINA_KONTO_ID,
  NINA_ID,
  'Nina Neu',
  20,
  [TOM_ID, 'Tom Teilzeit', true],
  NINA_ERSTELLT,
  '2026-12-18T17:02:23.593970Z',
);
export const NINA_OHNE = zeile(NINA_KONTO_ID, NINA_ID, 'Nina Neu', 20, null, NINA_ERSTELLT, '2026-12-18T17:02:23.618170Z');
export const TOM_KONTO = zeile(
  '65fe8f75-c568-49bd-aaf7-42a772d6373c',
  TOM_ID,
  'Tom Teilzeit',
  15,
  null,
  '2026-12-18T16:02:23.312786Z',
);

/** The account list per state of the workflow, in the order of the backend. */
export const KONTEN = {
  ben: [ALEX_KONTO, NINA_MIT_BEN, TOM_KONTO],
  tom: [ALEX_KONTO, NINA_MIT_TOM, TOM_KONTO],
  keiner: [ALEX_KONTO, NINA_OHNE, TOM_KONTO],
};
export type Stand = keyof typeof KONTEN;
