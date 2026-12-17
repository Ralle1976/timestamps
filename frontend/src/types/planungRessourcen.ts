/**
 * Planung (MS 9 Kapazitäts- & Ressourcenplaner) — Stammdaten:
 * Qualifikationen, Ressourcen, Stundensätze und Sperrzeiten.
 * Alle Formen sind auch über ./planung erreichbar. Dezimalwerte (Stunden,
 * Euro) kommen als String, Datumsangaben ISO-8601.
 */

// ===== Qualifikationen =====

export interface PlanQualifikationIn {
  /** Kurzcode, eindeutig je Mandant (max. 50 Zeichen). */
  code: string;
  bezeichnung: string;
  beschreibung?: string | null;
  ist_aktiv?: boolean;
}

export interface PlanQualifikation {
  id: string;
  code: string;
  bezeichnung: string;
  beschreibung: string | null;
  ist_aktiv: boolean;
}

/** In eine Ressource eingebettete Kurzform einer Qualifikation. */
export interface QualifikationKurz {
  id: string;
  code: string;
  bezeichnung: string;
}

// ===== Ressourcen =====

export type RessourceTyp = 'mitarbeiter' | 'fahrzeug' | 'maschine' | 'extern';
export type Arbeitstag = 'mo' | 'di' | 'mi' | 'do' | 'fr' | 'sa' | 'so';
export type SperrzeitTyp = 'wartung' | 'tuev_uvv' | 'abwesenheit' | 'sonstiges';

export interface RessourceIn {
  typ: RessourceTyp;
  /** Pflicht bei Fahrzeug/Maschine/Extern; bei Mitarbeitern stammt der Name vom Mitarbeiter. */
  name?: string | null;
  /** Pflicht bei typ = mitarbeiter und danach unveränderbar. */
  mitarbeiter_id?: string | null;
  /** Kennzeichen bzw. Inventarnummer (Fahrzeug und Maschine). */
  kennzeichen?: string | null;
  /** Nur bei Fahrzeugen: freie Kategorie (z. B. Transportfahrzeug, Kipper). */
  kategorie?: string | null;
  /** Kolonne einer Fahrzeug/Maschine/Externen. Bei Mitarbeitern nicht setzbar (422) — sie folgen dem Mitarbeiterstamm. */
  kolonne_id?: string | null;
  /** Nur bei Maschinen erlaubt (Bedienpflicht). */
  benoetigte_qualifikation_id?: string | null;
  /** null = der Kalender des Mandanten gilt. */
  arbeitstage?: Arbeitstag[] | null;
  /** Größer 0 und höchstens 24. */
  tages_soll_stunden?: string | null;
  ist_aktiv?: boolean;
}

/** PATCH /planung/ressourcen/{id}: typ und mitarbeiter_id sind unveränderbar. */
export type RessourcePatch = Omit<RessourceIn, 'typ' | 'mitarbeiter_id'>;

export interface RessourceQualifikation {
  qualifikation_id: string;
  code: string;
  bezeichnung: string;
  /** Tag der Ausstellung (yyyy-MM-dd). */
  ausgestellt_am: string | null;
  /** Leer = unbefristet; am genannten Tag noch gültig. */
  gueltig_bis: string | null;
}

export interface Ressource {
  id: string;
  typ: RessourceTyp;
  /** Anzeigename; bei Mitarbeitern der Name der Person. */
  name: string;
  mitarbeiter_id: string | null;
  kennzeichen: string | null;
  /** Nur bei Fahrzeugen gesetzt. */
  kategorie: string | null;
  kolonne_id: string | null;
  benoetigte_qualifikation: QualifikationKurz | null;
  arbeitstage: Arbeitstag[] | null;
  tages_soll_stunden: string | null;
  ist_aktiv: boolean;
  qualifikationen: RessourceQualifikation[];
}

export interface RessourceStundensatzIn {
  satz_eur: string;
  gueltig_von: string;
  gueltig_bis?: string | null;
}

export interface RessourceStundensatz {
  id: string;
  satz_eur: string;
  gueltig_von: string;
  gueltig_bis: string | null;
}

export interface RessourceSperrzeitIn {
  typ: SperrzeitTyp;
  /** Kalendertage (yyyy-MM-dd). */
  von: string;
  bis: string;
  /** Bei abwesenheit verboten (Art. 9 DSGVO) — die API lehnt es mit 422 ab. */
  bezeichnung?: string | null;
}

export interface RessourceSperrzeit {
  id: string;
  typ: SperrzeitTyp;
  /** Kalendertage (yyyy-MM-dd). */
  von: string;
  bis: string;
  bezeichnung: string | null;
}

export interface RessourceDetail extends Ressource {
  stundensaetze: RessourceStundensatz[];
  sperrzeiten: RessourceSperrzeit[];
}

/** Body von POST /planung/ressourcen/{id}/qualifikationen. */
export interface RessourceQualifikationIn {
  qualifikation_id: string;
  ausgestellt_am?: string | null;
  gueltig_bis?: string | null;
}

export type RessourceFilter = {
  typ?: RessourceTyp;
  ist_aktiv?: boolean;
  /** Wählt die Kolonne; Mitarbeiter folgen der Kolonne ihres Stammsatzes. */
  kolonne_id?: string;
};

/** Body von POST /planung/ressourcen/mitarbeiter/sync — ohne bestaetigt: true legt nichts an (422). */
export interface MitarbeiterSyncIn {
  bestaetigt: boolean;
}

/** Antwort von POST /planung/ressourcen/mitarbeiter/sync. */
export interface MitarbeiterSync {
  /** Anzahl neu angelegter Mitarbeiter-Ressourcen. */
  erstellt: number;
}
