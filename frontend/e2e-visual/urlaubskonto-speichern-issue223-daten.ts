/**
 * Daten für urlaubskonto-speichern-issue223.spec.ts (#223): die Konten mit ihren
 * Ständen und die Buchungen des Ledgers. Die Konten sind die Mitschrift aus
 * urlaubskonto-vorjahr-issue225-daten.ts (Alex und Nina im laufenden Jahr, Nina im
 * Vorjahr); Tom hat zunächst kein Konto und bekommt es im Test angelegt. Die Regeln
 * der Stände sind hier nicht abgebildet: Ein geänderter Anspruch geht unverändert in
 * Anspruch, Anteilig und Verbleibend, eine Buchung ändert den Stand nicht.
 */
import { ADMIN, ALEX, NINA, TOM } from './urlaubskonto-fenster-issue117-daten';
import {
  KONTEN,
  LAUFEND,
  VERFALL_AKTUELL,
  VERFALL_VORJAHR,
  VORJAHR,
} from './urlaubskonto-vorjahr-issue225-daten';
import { deDatum, tage } from './urlaubskonto-vorjahr-issue225-fixtures';

type Objekt = Record<string, unknown>;

/** Cells of an account row: name, Anspruch, Anteilig, Übertrag, Korrekturen, Verbraucht, Verbleibend, Verfall, Aktion. */
export function zeilenText(
  name: string,
  anspruch: number,
  uebertrag: number,
  verbraucht: number,
  verfall: string
): string[] {
  return [
    name,
    tage(anspruch),
    tage(anspruch),
    tage(uebertrag),
    '0,0 Tage',
    tage(verbraucht),
    tage(anspruch + uebertrag - verbraucht),
    deDatum(verfall),
    'Bearbeiten',
  ];
}

/** The rows of Alex and Nina as the page lists them at the start. */
export const ALEX_LAUFEND = zeilenText('Alex Admin', 30, 0, 0, VERFALL_AKTUELL);
export const NINA_LAUFEND = zeilenText('Nina Neu', 20, 0, 0, VERFALL_AKTUELL);
/** Last year lists Nina alone: her transfer expired, but belonged to that year. */
export const NINA_VORJAHR = zeilenText('Nina Neu', 20, 5, 5, VERFALL_VORJAHR);

/** Urlaubskonto mit seinem Stand, wie die API es ausgibt. */
export interface Zeile {
  konto: Objekt;
  stand: Objekt;
}

type Konto = Zeile['konto'] & {
  jahresanspruch_tage: number;
  uebertrag_tage: number;
};

export const BEWEGUNG_LAUFEND_ID = '9f0c3b7a-1d2e-4f3a-8b5c-6d7e8f9a0b1c';
const BEWEGUNG_VORJAHR_ID = '0e1a4c8b-2f3d-4a5b-9c6d-7e8f9a0b1c2d';

const TENANT = '87654321-4321-4321-4321-210987654321';
const GESETZT = '2026-12-18T10:28:22.672687Z';

/** Kennung von Alex' Konto im laufenden Jahr (aus der Mitschrift). */
export const ALEX_LAUFEND_ID = String(
  KONTEN.laufend.find((z) => z.konto.user_id === ALEX.id)?.konto.id
);

/** Urlaubskonto mit Stand; der Übertrag zählt, nichts ist verfallen. */
export function zeile(
  id: string,
  who: Objekt,
  jahr: number,
  anspruch: number,
  uebertrag: number,
  verbraucht: number
): Zeile {
  const verfall = `${jahr + 1}-03-31`;
  return {
    konto: {
      tenant_id: TENANT,
      created_at: GESETZT,
      updated_at: GESETZT,
      id,
      user_id: who.id,
      mitarbeiter_name: who.name,
      personalnummer: null,
      mitarbeiter_aktiv: true,
      vertreter_id: null,
      jahr,
      jahresanspruch_tage: anspruch,
      uebertrag_tage: uebertrag,
      eintrittsdatum: null,
      austrittsdatum: null,
      verfallen_am: verfall,
      verreichte_tage_snapshot: null,
      notiz: null,
    },
    stand: {
      jahr,
      jahresanspruch_tage: anspruch,
      anspruch_anteilig_tage: anspruch,
      uebertrag_tage: uebertrag,
      uebertrag_verfallen: false,
      verfallen_am: verfall,
      verbraucht_tage: verbraucht,
      bewegungen_tage: 0,
      verbleibend_tage: anspruch + uebertrag - verbraucht,
      gesamtkontingent_tage: anspruch + uebertrag,
    },
  };
}

/** Anfangsbestand: im laufenden Jahr Alex und Nina, im Vorjahr nur Nina. */
export function kontenAnfang(): Map<number, Zeile[]> {
  const ninaVorjahr = KONTEN.vorjahr.find((z) => z.konto.user_id === NINA.id);
  return new Map([
    [LAUFEND, structuredClone(KONTEN.laufend)],
    [VORJAHR, ninaVorjahr ? [structuredClone(ninaVorjahr)] : []],
  ]);
}

/** PATCH /urlaubskonten/{id}: die Felder übernehmen und den Stand fortschreiben. */
export function kontoAendern(z: Zeile, patch: Objekt): Zeile {
  Object.assign(z.konto, patch);
  const { jahresanspruch_tage, uebertrag_tage } = z.konto as Konto;
  const verbraucht = Number(z.stand.verbraucht_tage);
  Object.assign(z.stand, {
    jahresanspruch_tage: jahresanspruch_tage,
    anspruch_anteilig_tage: jahresanspruch_tage,
    uebertrag_tage: uebertrag_tage,
    verbleibend_tage: jahresanspruch_tage + uebertrag_tage - verbraucht,
    gesamtkontingent_tage: jahresanspruch_tage + uebertrag_tage,
  });
  return z;
}

/** POST /urlaubskonten: legt das Konto der Person des Bodies an und gibt es zurück. */
export function kontoAnlegen(
  konten: Map<number, Zeile[]>,
  body: Objekt,
  personen: Objekt[]
): Zeile {
  const jahr = Number(body.jahr);
  const who = personen.find((p) => p.id === body.user_id) ?? TOM;
  const neu = zeile(`konto-${String(who.id)}`, who, jahr, Number(body.jahresanspruch_tage), 0, 0);
  konten.get(jahr)?.push(neu);
  return neu;
}

/** Eine Buchung im Ledger, wie die API sie ausgibt. */
function bewegung(
  id: string,
  vorgangsart: string,
  betrag: number,
  jahr: number,
  gueltigAm: string,
  grund: string
): Objekt {
  return {
    id,
    tenant_id: TENANT,
    user_id: NINA.id,
    konto_typ: 'urlaub',
    vorgangsart,
    betrag,
    periode_jahr: jahr,
    periode_monat: null,
    gueltig_am: gueltigAm,
    grund,
    storniert_bewegung_id: null,
    lohn_export_batch_id: null,
    actor_user_id: ADMIN.id,
    created_at: GESETZT,
  };
}

/** Ninas Buchungen: je Jahr eine, damit die Tische der Jahre unterscheidbar sind. */
export function bewegungenAnfang(): Objekt[] {
  return [
    bewegung(BEWEGUNG_LAUFEND_ID, 'korrektur', 1, LAUFEND, `${LAUFEND}-06-30`, 'Korrektur im laufenden Jahr'),
    bewegung(BEWEGUNG_VORJAHR_ID, 'uebertrag', 5, VORJAHR, `${VORJAHR}-01-02`, 'Übertrag aus dem Vorjahr'),
  ];
}

/** POST /urlaubskonten/bewegungen: bucht für Nina und gibt die Buchung zurück. */
export function buchungAnlegen(bewegungen: Objekt[], body: Objekt): Objekt {
  const neu = bewegung(
    `b-buchung-${bewegungen.length}`,
    String(body.vorgangsart),
    Number(body.betrag),
    Number(body.periode_jahr),
    String(body.gueltig_am),
    String(body.grund)
  );
  bewegungen.push(neu);
  return neu;
}

/** POST /urlaubskonten/bewegungen/{id}/storno: die Gegenbuchung von heute. */
export function stornoAnlegen(bewegungen: Objekt[], id: string, grund: string): Objekt {
  const original = bewegungen.find((b) => b.id === id);
  const betrag = original ? -Number(original.betrag) : 0;
  const jahr = original ? Number(original.periode_jahr) : LAUFEND;
  const neu = bewegung(
    `b-storno-${bewegungen.length}`,
    'storno',
    betrag,
    jahr,
    new Date().toISOString().slice(0, 10),
    grund
  );
  neu.storniert_bewegung_id = id;
  bewegungen.push(neu);
  return neu;
}
