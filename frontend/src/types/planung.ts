/**
 * Planung (MS 9 Kapazitäts- & Ressourcenplaner)
 * JSON-Formen der API unter /api/v1/planung — Einstiegspunkt für alle
 * Planung-Typen (Stammdaten und Maschinenzeiten liegen in eigenen Dateien
 * und werden hier wieder exportiert). Vertragsdokument:
 * timestamps/docs/features/ms9-ressourcenplaner.md, Abschnitt 5.
 * Dezimalwerte (Stunden, Euro) kommen als String, Datumsangaben ISO-8601.
 */

export * from './planungRessourcen';
export * from './planungMaschinenzeit';
import type { Ressource } from './planungRessourcen';

// ===== Termine (Planer) =====

export type PlanStatus = 'entwurf' | 'vorgemerkt' | 'freigegeben' | 'bestaetigt' | 'abgeschlossen' | 'entfallen';
export type KonfliktTyp = 'doppelt_gebucht' | 'sperrzeit' | 'abwesenheit' | 'bediener_fehlt' | 'freier_tag';
export type KonfliktGrad = 'blockiert' | 'warnung';
export type Ampel = 'gruen' | 'gelb' | 'rot' | 'grau';

export interface TerminIn {
  titel: string;
  /** Zeitzonenbewusst (toISOString()) — naive Zeitstempel weist die API ab. */
  start: string;
  ende: string;
  auftrag_id?: string | null;
  kolonne_id?: string | null;
  notiz?: string | null;
  ausnahme_grund?: string | null;
  ressourcen_ids?: string[];
  /** Ausnahme: Samstag planen (Standard: skip). */
  include_saturdays?: boolean;
  /** Ausnahme: Sonntag planen (Standard: skip). */
  include_sundays?: boolean;
  /** Ausnahme: Feiertag planen (Standard: skip). */
  include_holidays?: boolean;
}

export interface Termin {
  id: string;
  titel: string;
  start: string;
  ende: string;
  status: PlanStatus;
  auftrag_id: string | null;
  auftrag_name: string | null;
  auftrag_adresse: string | null;
  kolonne_id: string | null;
  kolonne_name: string | null;
  serie_id: string | null;
  serie_start: string | null;
  ausnahme_grund: string | null;
  notiz: string | null;
  include_saturdays: boolean;
  include_sundays: boolean;
  include_holidays: boolean;
  ressourcen: Ressource[];
}

export interface Konflikt {
  typ: KonfliktTyp;
  grad: KonfliktGrad;
  meldung: string;
  ressource_id: string | null;
  ressource_name: string | null;
  eintrag_id: string | null;
  titel: string | null;
  von: string | null;
  bis: string | null;
  datum: string | null;
}

/** Antwort auf Erstellen, Ändern, Statuswechsel und Ersetzen. */
export interface TerminAntwort {
  eintrag: Termin;
  konflikte: Konflikt[];
  /** Mehrtägige Termine werden je erlaubtem Tag ein Block. */
  weitere: Termin[];
  /** ArbZG §9/§11 und §3b EStG bei Sonn-/Feiertags-Ausnahmen. */
  hinweise: string[];
}

/** Body des HTTP-409 bei blockierenden Konflikten: {detail: {message, konflikte}}. */
export interface KonfliktFehler {
  message: string;
  konflikte: Konflikt[];
}

export interface TerminStatusIn {
  status: PlanStatus;
  force?: boolean;
  /** Pflicht beim Überwechseln auf entfallen. */
  grund?: string;
}

export interface TerminErsetzenIn {
  ressource_id: string;
  ersatz_ressource_id: string;
  force?: boolean;
}

// ===== Zeitfenster (Query-Parameter) =====

/**
 * von/bis: ein Date wird ISO-8601 UTC übertragen, ein String unverändert
 * übernommen (ISO-Zeitstempel oder Kalendertag yyyy-MM-dd).
 */
export type Zeitfenster = {
  von?: string | Date;
  bis?: string | Date;
};

export type TerminFilter = Zeitfenster & {
  kolonne_id?: string;
  auftrag_id?: string;
  ressource_id?: string;
};

export type KapazitaetFilter = Zeitfenster & {
  kolonne_id?: string;
  ressource_ids?: string[];
  mitarbeiter_anzahl?: number;
  maschinen_anzahl?: number;
};

export type MaschinenzeitFilter = Zeitfenster & {
  ressource_id?: string;
};

// ===== Kapazität =====

export interface KapazitaetSumme {
  brutto_stunden: string;
  abwesenheit_stunden: string;
  netto_stunden: string;
  geplant_stunden: string;
  /** null ohne Datenbasis — dann ist die Ampel grau. */
  auslastung_prozent: string | null;
  ampel: Ampel;
}

export interface KapazitaetTag extends KapazitaetSumme {
  datum: string;
  ist_arbeitstag: boolean;
  ist_feiertag: boolean;
  /** Name des Feiertags. */
  feiertag: string | null;
}

/** Die Ampel steht nur in summe und in den Tagen — Kapazitaet selbst hat keine. */
export interface Kapazitaet {
  von: string;
  bis: string;
  datenbasis: 'vollstaendig' | 'unvollstaendig';
  hinweise: string[];
  summe: KapazitaetSumme;
  tage: KapazitaetTag[];
}

// ===== Sichtbarkeit für Mitarbeitende =====

export interface Horizont {
  sichtbarkeits_horizont_tage: number;
  /** Zeitpunkt, bis zu dem freigegebene Termine sichtbar sind: jetzt + Horizont (ISO-Zeitstempel). */
  sichtbar_bis: string;
}

// ===== Einstellungen (Planer) =====

export interface PlanungEinstellungIn {
  /** Ganze Zahl zwischen 1 und 365. */
  sichtbarkeits_horizont_tage: number;
  /** null = Mandantenwert. */
  kolonne_id: string | null;
}

export interface PlanungEinstellung {
  horizont_tage: number;
  kolonne_id: string | null;
  /** true = die Kolonne hat keinen eigenen Wert und folgt dem Mandanten. */
  geerbt: boolean;
}

// ===== Serien (Planer) =====

export type FeiertagsRegel = 'auslassen' | 'verschieben' | 'ignorieren';
export type FeiertagsStrategie = 'skip' | 'shift_next_workday' | 'include';

export interface SerieIn {
  titel: string;
  /** RRULE ohne DTSTART, z. B. "FREQ=WEEKLY;BYDAY=MO,TU". */
  rrule: string;
  /** Zeitzonenbewusst (toISOString()). */
  start: string;
  /** 1 bis 1440. */
  dauer_minuten: number;
  feiertags_regel?: FeiertagsRegel;
  auftrag_id?: string | null;
  kolonne_id?: string | null;
  beschreibung?: string | null;
  ressourcen_ids?: string[];
  /** Ausnahme: Samstag planen. */
  include_saturdays?: boolean;
  /** Ausnahme: Sonntag planen. */
  include_sundays?: boolean;
  /** Ausnahme: Feiertag planen. */
  include_holidays?: boolean;
  /** Alternative zur Feiertags-Regel: skip | shift_next_workday | include. */
  feiertags_strategie?: FeiertagsStrategie;
  /** Default true: Feiertage werden übersprungen. */
  skip_holidays?: boolean;
  /** Default true: Sonntage werden übersprungen. */
  skip_sundays?: boolean;
}

export interface Serie extends SerieIn {
  id: string;
  feiertags_regel: FeiertagsRegel;
  ressourcen_ids: string[];
  ist_aktiv: boolean;
  regel_text: string;
  generiert_bis: string | null;
  feiertags_strategie: FeiertagsStrategie;
  include_saturdays: boolean;
  include_sundays: boolean;
  include_holidays: boolean;
}

/** bis/ab sind Kalendertage (yyyy-MM-dd). */
export interface SerienZeitraum {
  bis: string;
  ab?: string;
}

export interface SerienVorschauTermin {
  serie_start: string;
  start: string;
  ende: string;
  feiertag: boolean;
  verschoben: boolean;
  /** false bei übersprungenem Feiertag, Sonntag oder freiem Tag. */
  wird_angelegt: boolean;
  /** sonntag | samstag | feiertag | arbeitstag */
  hindernis: string | null;
  existiert: boolean;
}

export interface SerienVorschau {
  anzahl: number;
  termine: SerienVorschauTermin[];
  hinweise: string[];
}

export interface SerieGenerierenIn extends SerienZeitraum {
  entwuerfe_ersetzen?: boolean;
}

export interface SerieGeneriert {
  erstellt: number;
  ersetzt: number;
  uebersprungen: number;
  hinweise: string[];
}
