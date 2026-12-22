/**
 * Daten der Mock-API für antraege-beschaeftigungsfenster-issue116.spec.ts
 * (GitHub Issue #116): drei offene Anträge, ihr Prüf-Kontext und die Sätze,
 * mit denen das Backend verweigert (app/services/antrag_beschaeftigungsfenster.py).
 */
export const ANTRAG_GEGANGEN_ID = 'aaaa1111-1111-1111-1111-111111111111';
export const ANTRAG_GEHT_ID = 'bbbb2222-2222-2222-2222-222222222222';
export const ANTRAG_FREI_ID = 'dddd4444-4444-4444-4444-444444444444';

export const AUSGESCHIEDEN = 'Mitarbeiter zum 30.06.2026 ausgeschieden.';
export const NACH_AUSTRITT =
  'Antragszeitraum (21.12.2026 – 24.12.2026) reicht über das Austrittsdatum (23.12.2026) hinaus.';
export const VORSCHLAG_NACH_AUSTRITT =
  'Antragszeitraum (22.12.2026 – 24.12.2026) reicht über das Austrittsdatum (23.12.2026) hinaus.';
const GEPLANT = 'Austritt geplant zum 23.12.2026.';

const TENANT = '11111111-1111-1111-1111-111111111111';
const ADMIN_ID = '12345678-1234-1234-1234-123456789013';
const MA_GEGANGEN_ID = '22345678-1234-1234-1234-123456789014';
const MA_GEHT_ID = '32345678-1234-1234-1234-123456789015';
const MA_AKTIV_ID = '42345678-1234-1234-1234-123456789016';

export type Persona = 'admin' | 'mitarbeiter';

export const ADMIN_USER = {
  id: ADMIN_ID,
  email: 'admin@demo.local',
  vorname: 'Rita',
  nachname: 'Sachbearbeitung',
  rolle: 'admin',
  tenant_id: TENANT,
  erfasst_eigene_zeit: false,
};

// Her account is still active although she left: she gets as far as filing (repro a)
export const GEGANGEN_USER = {
  id: MA_GEGANGEN_ID,
  email: 'nina@demo.local',
  vorname: 'Nina',
  nachname: 'Gegangen',
  rolle: 'mitarbeiter',
  tenant_id: TENANT,
  erfasst_eigene_zeit: false,
};

const UNENTSCHIEDEN = { genehmigt_von: null, genehmigt_am: null, ablehnungsgrund: null };

export const antraege = [
  {
    // Stock from before the exit, decided only now
    id: ANTRAG_GEGANGEN_ID,
    user_id: MA_GEGANGEN_ID,
    mitarbeiter_name: 'Nina Gegangen',
    mitarbeiter_aktiv: true,
    mitarbeiter_austrittsdatum: '2026-06-30',
    typ: 'urlaub',
    von_datum: '2026-12-01',
    bis_datum: '2026-12-04',
    dauer_stunden: 32,
    grund: 'Vor der Woche in Hamburg',
    status: 'offen',
    ...UNENTSCHIEDEN,
    created_at: '2026-11-20T09:00:00Z',
  },
  {
    id: ANTRAG_GEHT_ID,
    user_id: MA_GEHT_ID,
    mitarbeiter_name: 'Lukas Geht',
    mitarbeiter_aktiv: true,
    mitarbeiter_austrittsdatum: '2026-12-23',
    typ: 'urlaub',
    von_datum: '2026-12-21',
    bis_datum: '2026-12-24',
    dauer_stunden: 32,
    grund: 'Noch einmal frei vor dem letzten Tag',
    status: 'offen',
    ...UNENTSCHIEDEN,
    created_at: '2026-11-25T10:00:00Z',
  },
  {
    id: ANTRAG_FREI_ID,
    user_id: MA_AKTIV_ID,
    mitarbeiter_name: 'Lena Aktiv',
    mitarbeiter_aktiv: true,
    mitarbeiter_austrittsdatum: null,
    typ: 'urlaub',
    von_datum: '2027-01-04',
    bis_datum: '2027-01-06',
    dauer_stunden: 24,
    grund: 'Verlängertes Neujahr',
    status: 'offen',
    ...UNENTSCHIEDEN,
    created_at: '2026-12-01T08:00:00Z',
  },
];

const KONTO = {
  urlaubskonto_vorhanden: true,
  jahr: 2026,
  jahresanspruch_tage: 30,
  verbraucht_tage: 20,
  resturlaub_tage: 10,
  resturlaub_nach_genehmigung: 7,
  resturlaub_ueberschritten: false,
  kollisionen: [] as Array<never>,
};

export const kontexte: Record<string, Record<string, unknown>> = {
  [ANTRAG_GEGANGEN_ID]: {
    mitarbeiter_id: MA_GEGANGEN_ID,
    mitarbeiter_name: 'Nina Gegangen',
    mitarbeiter_aktiv: true,
    eintrittsdatum: '2024-04-01',
    austrittsdatum: '2026-06-30',
    ausgeschieden: true,
    beschaeftigungsstatus: 'ausgeschieden',
    antrag_nach_austritt: true,
    genehmigung_geblockt: false,
    beschaeftigungs_sperre_grund: AUSGESCHIEDEN,
    warnungen: [
      AUSGESCHIEDEN,
      'Antragszeitraum (01.12.2026 – 04.12.2026) reicht über das Austrittsdatum (30.06.2026) hinaus.',
    ],
  },
  [ANTRAG_GEHT_ID]: {
    mitarbeiter_id: MA_GEHT_ID,
    mitarbeiter_name: 'Lukas Geht',
    mitarbeiter_aktiv: true,
    eintrittsdatum: '2023-01-01',
    austrittsdatum: '2026-12-23',
    ausgeschieden: false,
    beschaeftigungsstatus: 'austritt_geplant',
    antrag_nach_austritt: true,
    genehmigung_geblockt: false,
    beschaeftigungs_sperre_grund: NACH_AUSTRITT,
    warnungen: [GEPLANT, NACH_AUSTRITT],
  },
  [ANTRAG_FREI_ID]: {
    mitarbeiter_id: MA_AKTIV_ID,
    mitarbeiter_name: 'Lena Aktiv',
    mitarbeiter_aktiv: true,
    eintrittsdatum: '2021-01-01',
    austrittsdatum: null,
    ausgeschieden: false,
    beschaeftigungsstatus: 'aktiv',
    antrag_nach_austritt: false,
    genehmigung_geblockt: false,
    beschaeftigungs_sperre_grund: null,
    warnungen: [],
  },
};

/** Prüf-Kontext eines Antrags: Beschäftigung, Urlaubskonto und Umfang des Antrags. */
export function pruefKontext(antrag: (typeof antraege)[number]): Record<string, unknown> {
  return {
    antrag_id: antrag.id,
    beantragte_arbeitstage: antrag.dauer_stunden / 8,
    geschaetzte_stunden: antrag.dauer_stunden,
    ...KONTO,
    ...kontexte[antrag.id],
  };
}
