/**
 * Analytics-Typen (Contract: app/schemas/analytics.py)
 * Wochen-/Monatsauswertung inkl. DATEV/CSV/PDF-Export.
 */

export type ZeitraumTyp = 'woche' | 'monat';
export type ComplianceStatus = 'gruen' | 'gelb' | 'rot' | 'keine_daten';
export type ExportArt = 'csv' | 'datev' | 'pdf';
export type DatevEncoding = 'utf-8-sig' | 'cp1252';
export type KpiTone = 'blue' | 'green' | 'amber' | 'red' | 'purple';

export interface AnalyticsZeitraum {
  typ: ZeitraumTyp;
  label: string;
  von: string;
  bis: string;
}

export interface AnalyticsMitarbeiter {
  user_id: string;
  name: string;
  personalnummer: string | null;
  kolonne_id: string | null;
  soll_stunden: number;
  ist_stunden: number;
  saldo_stunden: number;
  kumulativ_saldo_stunden: number;
  urlaub_stunden: number;
  krank_stunden: number;
  nacht_stunden: number;
  sonntag_stunden: number;
  feiertag_stunden: number;
  pausen_verstoesse: number;
  tages_verstoesse: number;
  ruhezeit_verstoesse: number;
  tage: number;
  compliance_status: ComplianceStatus;
  warnungen: string[];
  jarbschg_verstoesse: number;
  mutterschutz_aktiv: boolean;
  schutz_warnungen: string[];
}

export interface AnalyticsSumme {
  soll_stunden: number;
  ist_stunden: number;
  saldo_stunden: number;
  kumulativ_saldo_stunden: number;
  urlaub_stunden: number;
  krank_stunden: number;
  nacht_stunden: number;
  sonntag_stunden: number;
  feiertag_stunden: number;
  pausen_verstoesse: number;
  tages_verstoesse: number;
  ruhezeit_verstoesse: number;
  mitarbeiter: number;
  compliance_status: ComplianceStatus;
}

export interface AnalyticsSerienPunkt {
  label: string;
  von: string;
  bis: string;
  soll_stunden: number;
  ist_stunden: number;
  saldo_stunden: number;
}

export interface AnalyticsUebersicht {
  zeitraum: AnalyticsZeitraum;
  kennzahlen: AnalyticsMitarbeiter[];
  summe: AnalyticsSumme;
  serie: AnalyticsSerienPunkt[];
  hinweise: string[];
  gesamt_mitarbeiter: number;
  limit: number;
  offset: number;
}

export interface AnalyticsQuery {
  zeitraum: ZeitraumTyp;
  stichtag?: string;
  user_id?: string;
  kolonne_id?: string;
  limit?: number;
  offset?: number;
}

export interface ZeitkarteMitarbeiter {
  user_id: string;
  name: string;
  personalnummer: string | null;
  kolonne_name: string | null;
  rolle: string | null;
  ist_festgehalt?: boolean;
  employment_type?: string;
}

export interface ZeitkarteAuswahl {
  user_id: string;
  name: string;
  personalnummer: string | null;
}

export interface ZeitkarteKonto {
  key: string;
  label: string;
  enabled: boolean;
  wert: string;
  untertitel?: string | null;
  ampel: 'gruen' | 'gelb' | 'rot' | string;
}

export interface ZeitkarteRetroDelta {
  id: string;
  ursprung_periode: string;
  datum: string;
  lohnart: string;
  stunden_delta: number;
  grund: string;
}

export interface ZeitkarteTag {
  datum: string;
  wochentag: string;
  ist_wochenende: boolean;
  ist_feiertag: boolean;
  feiertag_name: string | null;
  kommen: string | null;
  gehen: string | null;
  pause_minuten: number;
  soll_stunden: number;
  ist_stunden: number;
  saldo_stunden: number;
  nacht_stunden: number;
  sonntag_stunden: number;
  feiertag_stunden: number;
  status_typ: string;
  status_kuerzel: string;
  status_label: string;
  lohn_wertung: string;
  hinweise: string[];
  roh_kommen?: string | null;
  roh_gehen?: string | null;
  roh_pause_minuten?: number;
  roh_stunden?: number;
  roh_hash_prefix?: string | null;
  auftrag_roh_stunden?: number;
  auto_pause_konflikt_offen?: boolean;
  notizen_intern?: string[];
  notizen_kunde?: string[];
  bewertung_aenderungen?: string[];
  modifiziert?: boolean;
  event_timezones?: string[];
  ortszeit_kommen?: string | null;
  ortszeit_gehen?: string | null;
}

export interface ZeitkarteZusammenfassung {
  soll_stunden: number;
  ist_stunden: number;
  saldo_stunden: number;
  kumulativ_saldo_stunden: number;
  pausen_minuten: number;
  pausen_stunden: number;
  zuschlaege_gesamt_stunden: number;
  nacht_stunden: number;
  sonntag_stunden: number;
  feiertag_stunden: number;
  urlaub_tage: number;
  urlaub_stunden: number;
  krank_mit_lfz_tage: number;
  krank_mit_lfz_stunden: number;
  krank_ohne_lfz_tage: number;
  krank_ohne_lfz_stunden: number;
  ueberstundenabbau_tage: number;
  ueberstundenabbau_stunden: number;
  sonstige_fehlzeit_tage: number;
  sonstige_fehlzeit_stunden: number;
  arbeitstage_anzahl: number;
  compliance_status: ComplianceStatus;
  lohnbuero_hinweis: string;
}

export interface ZeitkarteDaten {
  zeitraum: AnalyticsZeitraum;
  mitarbeiter: ZeitkarteMitarbeiter;
  auswaehlbare_mitarbeiter: ZeitkarteAuswahl[];
  tage: ZeitkarteTag[];
  konten?: ZeitkarteKonto[];
  retro_deltas?: ZeitkarteRetroDelta[];
  zusammenfassung: ZeitkarteZusammenfassung;
}
