/**
 * Schicht-Zeiten fuer die Konfliktregeln von Planer 2.0: Slot-Standardzeiten
 * (frueh 06-14, tag 08-17, spaet 14-22, nacht 22-06) oder echte Einsatzzeiten.
 * Nacht kreuzt Mitternacht — das Ende liegt dann ueber 24.
 */
import type { EinsatzOut, Slot } from '../../../services/planungstafelService';

export const SLOT_STD: Record<Slot, [number, number]> = {
  frueh: [6, 14], tag: [8, 17], spaet: [14, 22], nacht: [22, 30],
};
export const SLOTS: Slot[] = ['frueh', 'tag', 'spaet', 'nacht'];
export const SLOT_KURZ: Record<Slot, string> = { frueh: 'Früh', tag: 'Tag', spaet: 'Spät', nacht: 'Nacht' };
/** Ein Buchstabe je Slot fuer dichte Zellen (2 Wochen, Monat). */
export const SLOT_BUCHSTABE: Record<Slot, string> = { frueh: 'F', tag: 'T', spaet: 'S', nacht: 'N' };
/**
 * Mindest-Wegezeit in Minuten. Die Vorschau rechnet nur mit ihm; der Server
 * verlangt zusaetzlich die Fahrzeit, wenn beide Auftraege einen Standort haben
 * (wegezeit_service) — diese Luecken erscheinen nach dem Speichern als Hinweis.
 */
export const WEGEZEIT_PUFFER_MIN = 30;
/** Ruhezeit nach ArbZG § 5 in Stunden — ebenfalls auf Server und Client identisch. */
export const RUHEZEIT_MIN_STUNDEN = 11;

function stunde(s: string): number {
  return Number(s.slice(0, 2)) + Number(s.slice(3, 5)) / 60;
}

/** [Beginn, Ende] in Stunden; Ende > 24 heisst Folgetag. */
export function zeitBereich(e: {
  slot: string; start_zeit: string | null; end_zeit: string | null;
}): [number, number] {
  if (e.start_zeit && e.end_zeit) {
    const von = stunde(e.start_zeit);
    const bis = stunde(e.end_zeit);
    // Ende == Beginn ist ein Null-Einsatz, kein 24-h-Einsatz
    return [von, bis >= von ? bis : bis + 24];
  }
  return SLOT_STD[e.slot as Slot] ?? SLOT_STD.tag;
}

export interface ZeitPruefung { text: string; hart: boolean }

/** Tagesabstand in ganzen Tagen; negativ heisst: spaeter liegt frueher. */
function tageAb(fruher: string, spaeter: string): number {
  return Math.round(
    (Date.parse(`${spaeter}T00:00:00Z`) - Date.parse(`${fruher}T00:00:00Z`)) / 86400000,
  );
}

/**
 * Wegezeit-Regel gegen Einsaetze desselben Tages und der Nachbartage (die
 * Nachtschicht endet ja am Folgetag): gleicher Slot und gleicher Auftrag
 * zaehlen nicht. Luecke unter dem Puffer ist ein Hinweis, Ueberschneidung ist
 * hart; die Fahrt zwischen zwei Auftraegen kennt nur der Server.
 */
export function zeitKonflikte(
  bestehende: EinsatzOut[],
  neu: {
    datum: string; slot: Slot; start_zeit: string | null; end_zeit: string | null; auftrag_id: string | null;
  },
): ZeitPruefung[] {
  const [von, bis] = zeitBereich(neu);
  const out: ZeitPruefung[] = [];
  for (const b of bestehende) {
    const abstand = tageAb(neu.datum, b.datum);
    if (Math.abs(abstand) > 1 || b.status === 'abgesagt' || b.slot === neu.slot) continue;
    if (!neu.auftrag_id || !b.auftrag_id || b.auftrag_id === neu.auftrag_id) continue;
    const [bVon, bBis] = zeitBereich(b);
    const versatz = abstand * 24; // verschiebt b auf den Tag von neu
    const bVonHeute = bVon + versatz;
    const bBisHeute = bBis + versatz;
    const luecke = bVonHeute >= von ? bVonHeute - bis : von - bBisHeute;
    const name = b.auftrag_name ?? SLOT_KURZ[b.slot] ?? b.slot;
    if (luecke < 0) {
      out.push({ text: `Zeiten überschneiden sich mit ${name}`, hart: true });
    } else if (luecke * 60 < WEGEZEIT_PUFFER_MIN) {
      const min = Math.round(luecke * 60);
      out.push({ text: min === 0 ? `Keine Wegezeit zu ${name}` : `Nur ${min} min Wegezeit zu ${name}`, hart: false });
    }
  }
  return out;
}
