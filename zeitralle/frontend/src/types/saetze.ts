/**
 * Temporale Saetze, Vier-Augen-Freigaben und Nachkalkulation (MS 4).
 * Geldwerte kommen vom Backend als str mit zwei Nachkommastellen ("12.50").
 */

export interface Qualifikation {
  id: string;
  name: string;
  beschreibung: string | null;
  is_active: boolean;
}

/** Eine zeitliche Version eines Satzes (Basis aller vier Satztabelle-Typen). */
export interface SatzVersion {
  id: string;
  lohnsatz_eur: string | null;
  kostensatz_eur: string | null;
  satz_eur: string | null;
  prozent: string | null;
  fix_eur: string | null;
  gueltig_von: string;
  gueltig_bis: string | null;
  erstellt_von: string | null;
  grund: string;
  created_at: string;
}

export interface MitarbeiterStundensatzResponse extends SatzVersion {
  mitarbeiter_id: string;
}

export interface QualifikationSatzResponse extends SatzVersion {
  qualifikation_id: string;
}

export interface VerrechnungssatzResponse extends SatzVersion {
  auftrag_id: string | null;
  leistung: string;
}

export interface ZuschlagssatzResponse extends SatzVersion {
  typ: string;
  qualifikation_id: string | null;
}

export interface QualifikationMitSaetzen extends Qualifikation {
  satze_versionen: QualifikationSatzResponse[];
}

// ===== Vier-Augen-Freigaben =====

export type VierAugenAktion =
  | 'sammel_storno'
  | 'export_wiedereroeffnung'
  | 'satz_aenderung'
  | 'dsgvo_anonymisierung'
  | 'mfa_reset';

export type VierAugenStatus = 'offen' | 'freigegeben' | 'abgelehnt' | 'abgelaufen';

export interface Freigabe {
  id: string;
  aktion: VierAugenAktion;
  ziel_referenz: Record<string, unknown>;
  payload: Record<string, unknown> | null;
  grund: string;
  angefordert_von: string | null;
  freigegeben_von: string | null;
  antragsteller_name: string | null;
  freigeber_name: string | null;
  status: VierAugenStatus;
  ablehnungsgrund: string | null;
  ausfuehrung_ergbnis: string | null;
  angefordert_am: string;
  entschieden_am: string | null;
  ablauf_am: string;
}

// ===== Nachkalkulation =====

export interface NachkalkulationAnfrage {
  zeitraum_von: string;
  zeitraum_bis: string;
  auftrag_id?: string;
  kolonne_id?: string;
}

export interface NachkalkulationZuschlag {
  typ: string;
  stunden: number;
  betrag_eur: string;
  quelle: string;
}

export interface NachkalkulationZeile {
  mitarbeiter_id: string;
  mitarbeiter_name: string;
  qualifikation_name: string | null;
  tag: string | null;
  stunden: number;
  satz_basis: string;
  lohnsatz_eur: string | null;
  kostensatz_eur: string | null;
  zuschlaege: NachkalkulationZuschlag[];
  lohn_eur: string;
  kosten_eur: string;
  verrechnung_eur: string;
  deckungsbeitrag_eur: string;
}

export interface NachkalkulationSumme {
  stunden: number;
  zuschlag_eur: string;
  lohn_eur: string;
  kosten_eur: string;
  verrechnung_eur: string;
  deckungsbeitrag_eur: string;
}

export interface NachkalkulationGruppe {
  auftrag_id: string | null;
  auftrag_name: string | null;
  kolonne_id: string | null;
  kolonne_name: string | null;
  zeilen: NachkalkulationZeile[];
  summe: NachkalkulationSumme | null;
}

export interface NachkalkulationResponse {
  zeitraum_von: string;
  zeitraum_bis: string;
  gruppen: NachkalkulationGruppe[];
  summen: NachkalkulationSumme;
  warnungen: string[];
}

/** 409-Antwort des Backends bei rückwirkender Änderung / Überschneidung. */
export interface SaetzeFehler {
  code: 'vier_augen_erforderlich' | 'satz_ueberschneidung';
  message: string;
  zeitraum_von?: string;
}

// ===== Requests (Satz anlegen / Zeitraum aendern / Freigabe) =====

export interface SatzBasisRequest {
  gueltig_von: string;
  gueltig_bis?: string | null;
  grund: string;
}

export interface MitarbeiterStundensatzCreate extends SatzBasisRequest {
  mitarbeiter_id: string;
  lohnsatz_eur?: string | null;
  kostensatz_eur?: string | null;
}

export interface QualifikationSatzCreate extends SatzBasisRequest {
  qualifikation_id: string;
  lohnsatz_eur?: string | null;
  kostensatz_eur?: string | null;
}

export interface VerrechnungssatzCreate extends SatzBasisRequest {
  auftrag_id?: string | null;
  leistung: string;
  satz_eur: string;
}

export interface ZuschlagssatzCreate extends SatzBasisRequest {
  typ: 'ueberstunden' | 'nacht' | 'sonntag' | 'feiertag' | 'zulage';
  qualifikation_id?: string | null;
  prozent?: string | null;
  fix_eur?: string | null;
}

export interface SatzZeitraumUpdate {
  gueltig_bis?: string | null;
  grund: string;
}

export interface FreigabeAnfordernRequest {
  aktion: VierAugenAktion;
  ziel_referenz: Record<string, unknown>;
  payload?: Record<string, unknown> | null;
  grund: string;
}

export interface FreigabeEntscheidungRequest {
  entscheidung: 'freigegeben' | 'abgelehnt';
  ablehnungsgrund?: string;
}

export interface FreigabeAusfuehrungResponse {
  freigabe: Freigabe;
  ergebnis: Record<string, unknown>;
}
