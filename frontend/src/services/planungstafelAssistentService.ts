/**
 * Planungstafel Assistent (Planer 2.0, Slice 2): Woche kopieren,
 * Ersatz-Vorschlag fuer einen Einsatz mit Konflikt und die Hinweise
 * (Badges) der Tafel. Pfade gem. routers/planungstafel_assistent.py.
 */
import apiClient from './api';
import type { EinsatzOut, EinsatzPayload, Slot } from './planungstafelService';

/** Warum ein Einsatz beim Kopieren übersprungen wurde. */
export type WocheKopierenGrund =
  | 'abwesenheit' | 'feiertag' | 'doppelbelegung' | 'maschinenkonflikt'
  | 'ruhezeit' | 'qualifikation' | 'auftrag_inaktiv' | 'deaktiviert';

export interface WocheKopierenEintrag {
  quell_einsatz_id: string;
  /** Name der Zeile (Mitarbeiter, Fahrzeug oder Maschine). */
  name: string;
  /** Tag in der Zielwoche. */
  datum: string;
  slot: Slot;
  auftrag_name: string | null;
  /** Erst nach dem echten Kopieren gesetzt; in der Vorschau null. */
  einsatz_id: string | null;
}

export interface WocheKopierenUebersprungen extends WocheKopierenEintrag {
  typ: WocheKopierenGrund;
  grund: string;
}

export interface WocheKopierenRequest {
  /** Beliebiger Tag der Quellwoche; der Server rechnet auf Montag um. */
  quell_von: string;
  ziel_von: string;
  /** Standard: nur Vorschau, es wird nichts gespeichert. */
  dry_run?: boolean;
}

export interface WocheKopierenResponse {
  dry_run: boolean;
  quell_von: string;
  ziel_von: string;
  uebernommen: WocheKopierenEintrag[];
  uebersprungen: WocheKopierenUebersprungen[];
}

/** Kandidat, der einen Einsatz mit Mitarbeiter-Konflikt übernehmen kann. */
export interface ErsatzKandidat {
  mitarbeiter_id: string;
  name: string;
  kolonne_id: string | null;
  kolonne_name: string | null;
  /** Kolonne des Mitarbeiters, der bisher eingeplant war. */
  gleiche_kolonne: boolean;
  /**
   * Luftlinie zum nächsten anderen Einsatz des Kandidaten am selben Tag. Null ohne
   * Koordinaten oder ohne weiteren Einsatz — dann muss niemand fahren, der Kandidat steht vorn.
   */
  entfernung_m: number | null;
  /** Weiche Hinweise (z. B. Wegezeit) — der Kandidat ist trotzdem frei. */
  hinweise: string[];
}

export interface ErsatzVorschlag {
  einsatz_id: string;
  /** Warum der Einsatz so nicht bleiben kann. */
  konflikte: string[];
  /** Beste Kandidaten zuerst; freie und qualifizierte Mitarbeiter. */
  vorschlaege: ErsatzKandidat[];
}

export type HinweisTyp = 'qualifikation' | 'horizont';

/** Server-Hinweis an genau einem Einsatz — Grundlage der Badges. */
export interface TafelHinweis {
  typ: HinweisTyp;
  einsatz_id: string;
  text: string;
}

export interface HinweiseResponse {
  von: string;
  bis: string;
  hinweise: TafelHinweis[];
}

/** Kopiert die aktiven Einsätze einer Woche in eine andere; nur konfliktfreie Einsätze werden angelegt. */
export async function wocheKopieren(data: WocheKopierenRequest): Promise<WocheKopierenResponse> {
  const response = await apiClient.post<WocheKopierenResponse>('/planungstafel/woche-kopieren', data);
  return response.data;
}

export async function getErsatzvorschlag(einsatzId: string): Promise<ErsatzVorschlag> {
  const response = await apiClient.get<ErsatzVorschlag>('/planungstafel/ersatzvorschlag', {
    params: { einsatz_id: einsatzId },
  });
  return response.data;
}

export async function getHinweise(von: string, bis: string): Promise<HinweiseResponse> {
  const response = await apiClient.get<HinweiseResponse>('/planungstafel/hinweise', { params: { von, bis } });
  return response.data;
}

/**
 * Payload für das Umhängen: Tag, Schicht, Auftrag, Maschine, Zeiten und Notiz
 * bleiben, der Mitarbeiter wechselt. Die Kolonne gehört dem Mitarbeiter —
 * ohne eigene Kolonne bleibt der Einsatz ohne (die Kolonne des bisherigen
 * Mitarbeiters wäre falsch).
 */
export function ersatzPayload(einsatz: EinsatzOut, kandidat: ErsatzKandidat): EinsatzPayload {
  return {
    mitarbeiter_id: kandidat.mitarbeiter_id,
    ressource_id: null,
    datum: einsatz.datum,
    slot: einsatz.slot,
    status: einsatz.status,
    auftrag_id: einsatz.auftrag_id,
    kolonne_id: kandidat.kolonne_id ?? null,
    maschine_id: einsatz.maschine_id,
    start_zeit: einsatz.start_zeit,
    end_zeit: einsatz.end_zeit,
    notiz: einsatz.notiz,
  };
}
