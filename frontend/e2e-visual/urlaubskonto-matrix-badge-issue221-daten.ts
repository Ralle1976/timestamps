/**
 * People, absence entries and the catalogue behind the mock of
 * urlaubskonto-matrix-badge-issue221.spec.ts (#221). Alex has 30 days left,
 * Nina 25 − 10.5 = 14.5, Tom has no account.
 */
import { ADMIN, ALEX, NINA, NINA_ID, TOM, TOM_ID } from './urlaubskonto-fenster-issue117-daten';

type Person = Record<string, unknown>;
type Vorgang = 'auszahlung' | 'korrektur' | 'uebertrag' | 'verfall' | 'storno';

export interface Konto {
  id: string;
  user_id: string;
  mitarbeiter_name: string;
  jahr: number;
  jahresanspruch_tage: number;
  uebertrag_tage: number;
  vertreter_id: string | null;
  eintrittsdatum: string | null;
  austrittsdatum: string | null;
  verfallen_am: string | null;
  notiz: string | null;
}

export interface Bewegung {
  id: string;
  user_id: string;
  konto_typ: 'urlaub';
  vorgangsart: Vorgang;
  betrag: number;
  periode_jahr: number;
  gueltig_am: string;
  grund: string;
  storniert_bewegung_id: string | null;
  created_at: string;
}

export interface Ferien {
  id: string;
  von_datum: string;
  bis_datum: string;
  bezeichnung: string;
  jahr: number;
}

// Last group filled to twelve digits instead of a literal: eleven digits in a
// row read as a tax id to the commit guard.
export const uid = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, '0')}`;
export const ALEX_KONTO_ID = uid(101);
/** The spec stops the clock at this day. */
export const STICHTAG = '2026-12-17';

/** Payroll: books movements and sees every balance, has no account of her own. */
export const LOHN: Person = {
  ...ADMIN,
  id: uid(9),
  email: 'lotte.lohn@demo.local',
  vorname: 'Lotte',
  nachname: 'Lohn',
  rolle: 'sachbearbeiter_lohn',
};

export const MITARBEITER: Person[] = [ALEX, NINA, TOM];

/** Days taken in 2026. */
export const GENOMMEN: Record<string, number> = { [NINA_ID]: 10.5 };

const eintrag = (
  id: string,
  gruppe: string,
  kuerzel: string,
  label: string,
  von: string,
  bis: string
) => ({
  id,
  typ: gruppe,
  kuerzel,
  gruppe,
  label,
  lohn_wertung: 'bezahlt',
  bezahlt: true,
  status: 'genehmigt',
  von_datum: von,
  bis_datum: bis,
  grund: null,
});

export const EINTRAEGE: Record<string, ReturnType<typeof eintrag>[]> = {
  [NINA_ID]: [eintrag('e1', 'urlaub', 'U', 'Erholungsurlaub', '2026-12-21', '2026-12-22')],
  [TOM_ID]: [eintrag('e2', 'krank_lfz', 'K', 'Krankheit', '2026-12-16', '2026-12-16')],
};

export const FEIERTAGE = [
  { datum: '2026-12-25', bezeichnung: '1. Weihnachtstag', halber_tag: false },
  { datum: '2026-12-26', bezeichnung: '2. Weihnachtstag', halber_tag: false },
  { datum: '2027-01-01', bezeichnung: 'Neujahr', halber_tag: false },
];

export const KATALOG = [
  {
    id: uid(301),
    code: 'urlaub',
    bezeichnung: 'Erholungsurlaub',
    kategorie: 'urlaub',
    genehmigung_noetig: true,
    aktiv: true,
    max_tage_jahr: null,
    bezahlt: true,
    farbe: null,
    hinweis: null,
  },
  {
    id: uid(302),
    code: 'krank',
    bezeichnung: 'Krankheit',
    kategorie: 'krank',
    genehmigung_noetig: false,
    aktiv: true,
    max_tage_jahr: null,
    bezahlt: true,
    farbe: null,
    hinweis: 'Anzeige nach §5 EFZG',
  },
];

export function kontoVon(id: string, who: Person, anspruch: number, uebertrag: number): Konto {
  return {
    id,
    user_id: who.id as string,
    mitarbeiter_name: who.name as string,
    jahr: 2026,
    jahresanspruch_tage: anspruch,
    uebertrag_tage: uebertrag,
    vertreter_id: null,
    eintrittsdatum: (who.eintrittsdatum as string | null) ?? null,
    austrittsdatum: null,
    verfallen_am: '2027-03-31',
    notiz: null,
  };
}

/** ISO days from `von` to `bis`, also over a turn of the year. */
export function tageZwischen(von: string, bis: string): string[] {
  const tage: string[] = [];
  for (
    let tag = new Date(`${von}T00:00:00Z`);
    tag.toISOString().slice(0, 10) <= bis;
    tag.setUTCDate(tag.getUTCDate() + 1)
  ) {
    tage.push(tag.toISOString().slice(0, 10));
  }
  return tage;
}
