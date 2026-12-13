/**
 * Planung (MS 9 Kapazitäts- & Ressourcenplaner) — Maschinenzeiten und
 * Nachkalkulation. Alle Formen sind auch über ./planung erreichbar.
 * Dezimalwerte (Stunden, Euro) kommen als String, Datumsangaben ISO-8601.
 */

export interface MaschinenzeitIn {
  ressource_id: string;
  auftrag_id: string;
  /** Zeitzonenbewusst (toISOString()) — naive Zeitstempel weist die API ab. */
  start: string;
  /** Leer = die Maschine läuft; ein zweiter laufender Eintrag je Maschine ist 409. */
  ende?: string | null;
  plan_eintrag_id?: string | null;
  mitarbeiter_id?: string | null;
  pause_minuten?: number;
  notiz?: string | null;
}

export interface Maschinenzeit {
  id: string;
  ressource_id: string;
  auftrag_id: string | null;
  plan_eintrag_id: string | null;
  mitarbeiter_id: string | null;
  start: string;
  ende: string | null;
  pause_minuten: number;
  notiz: string | null;
  dauer_stunden: string;
  storniert: boolean;
  storno_grund: string | null;
  storno_am: string | null;
}

export interface NachkalkulationPosten {
  ressource_id: string;
  name: string;
  stunden: string;
  /** null, wenn zum Startzeitpunkt kein Satz galt. */
  satz_eur: string | null;
  betrag_eur: string | null;
}

export interface Nachkalkulation {
  auftrag_id: string;
  gesamt_stunden: string;
  gesamt_betrag_eur: string;
  /** Anzahl Posten ohne gültigen Satz. */
  ohne_satz: number;
  posten: NachkalkulationPosten[];
}
