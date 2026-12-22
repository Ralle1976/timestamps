/**
 * Database Types
 * Matches the PostgreSQL schema of the backend (SQLAlchemy models / migrations)
 */

/** TimeStamps v2 (MS 1): Stempel vs. Verwaltung ist entkoppelt — der
 * Stempel-Zugang hängt am Flag erfasst_eigene_zeit, nicht an der Rolle. */
import type {
  AuftragStandort,
  GpsCaptureFields,
  GpsPlatform,
  GpsSourceHint,
  GpsStatus,
  GpsZoneStatus,
} from './gps';

export type UserRole =
  | 'admin'
  | 'kolonnenführer'
  | 'mitarbeiter'
  | 'disponent'
  | 'projektleiter'
  | 'sachbearbeiter_lohn'
  | 'pruefer_readonly';
export type ErfassungsModus = 'kommen_gehen' | 'auftragsbezogen' | 'kolonne' | 'multikolonne';
export type TimeEntryType = 'kommen' | 'gehen' | 'pause_start' | 'pause_ende' | 'dienstgang';
export type ApplicationType =
  | 'urlaub'
  | 'krank'
  | 'krank_ohne_lfz'
  | 'fza'
  | 'gleitzeit'
  | 'sonderurlaub'
  | 'unbezahlt'
  | 'kind_krank'
  | 'berufsschule'
  | 'fortbildung'
  | 'mutterschutz'
  | 'elternzeit'
  | 'kurzarbeit'
  | 'saison_kug';
// 'angezeigt' = Krankmeldung (Anzeige statt Antrag, §5 EFZG) — wird direkt
// mit diesem Status angelegt, kein Genehmigungs-Workflow.
export type ApplicationStatus =
  | 'offen'
  | 'gegenvorschlag'
  | 'genehmigt'
  | 'abgelehnt'
  | 'zurückgezogen'
  | 'storniert'
  | 'angezeigt';
export type ProjectStatus = 'aktiv' | 'pausiert' | 'abgeschlossen' | 'archiviert';
export type RoundingType = 'keine' | '5_min' | '15_min' | '30_min';
export type SubscriptionTier = 'basic' | 'pro' | 'enterprise';

export interface Tenant {
  id: string;
  name: string;
  slug: string;
  created_at: string;
  updated_at: string;
  is_active: boolean;
  max_users: number;
  subscription_tier: SubscriptionTier;
}

export interface TenantSettings {
  id: string;
  tenant_id: string;
  rundung: RoundingType;
  auto_ausstempelung: boolean;
  auto_ausstempelung_zeit: string;
  pause_automatisch: boolean;
  pause_dauer: string;
  erlaubte_edit_tage: number;
  created_at: string;
  updated_at: string;
}

export interface Mitarbeiter {
  id: string;
  tenant_id: string;
  auth_user_id?: string;
  email: string;
  name: string;
  vorname?: string;
  nachname?: string;
  namenskuerzel?: string;
  personalnummer?: string;
  abteilung?: string;
  stammabteilung?: string;
  qualifikation_id?: string;
  eintrittsdatum?: string;
  austrittsdatum?: string;
  rolle: UserRole;
  kolonne_id?: string;
  erfassungsmodus?: ErfassungsModus;
  telefon?: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Kolonne {
  id: string;
  tenant_id: string;
  name: string;
  beschreibung?: string;
  kolonnenführer_id?: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

// MS 2: Zwei-Schichten-Zeitmodell — Schicht B (Auftrags-/Leistungsbuchung)
export type AuftragsTyp = 'kunde' | 'intern';
export type BuchungsModus = 'einzelbuchung' | 'kolonne' | 'multikolonne';
export type LeistungEinheit = 'h' | 'stk' | 'm' | 'm2' | 'pauschal';

export interface Auftrag {
  id: string;
  tenant_id: string;
  name: string;
  nummer?: string;
  beschreibung?: string;
  kunde?: string;
  adresse?: string;
  start_datum?: string;
  ende_datum?: string;
  status: ProjectStatus;
  budget_stunden?: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  /** kunde = Abrechnungsauftrag, intern = interner Gemeinkosten-Sammelauftrag (immer aktiv, nicht löschbar) */
  typ?: AuftragsTyp;
  standorte?: AuftragStandort[];
}

export interface Zeiteintrag {
  id: string;
  tenant_id: string;
  user_id: string;
  typ: TimeEntryType;
  auftrag_id?: string;
  kolonne_id?: string;
  timestamp: string;
  timestamp_gerundet?: string;
  notiz?: string;
  gps_lat?: number;
  gps_lng?: number;
  device_info?: string;
  is_manual: boolean;
  created_at: string;
  updated_at: string;
}

export interface Antrag {
  id: string;
  tenant_id: string;
  user_id: string;
  typ: ApplicationType;
  von_datum: string;
  bis_datum: string;
  dauer_stunden?: number;
  grund?: string;
  status: ApplicationStatus;
  genehmigt_von?: string;
  genehmigt_am?: string;
  ablehnungsgrund?: string;
  created_at: string;
  updated_at: string;
}

export interface AuditLog {
  id: string;
  tenant_id: string;
  aktion: string;
  entitaet_typ: string;
  entitaet_id: string;
  user_id?: string;
  alt_wert?: Record<string, unknown>;
  neuer_wert?: Record<string, unknown>;
  ip_adresse?: string;
  user_agent?: string;
  timestamp: string;
}

export interface Arbeitszeitkonto {
  id: string;
  tenant_id: string;
  user_id: string;
  monat: string;
  soll_stunden: number;
  ist_stunden: number;
  überstunden: number;
  urlaub_stunden: number;
  krank_stunden: number;
  created_at: string;
  updated_at: string;
}

// ===== MS 2: Aufträge/Leistungen & Zeitbuchungen (Schicht B) =====

export type Kategorie4Quadrant =
  | 'produktiv_bezahlt'
  | 'produktiv_unbezahlt'
  | 'unproduktiv_bezahlt'
  | 'unproduktiv_unbezahlt';

export interface AuftragLeistung {
  id: string;
  auftrag_id: string;
  tenant_id: string;
  name: string;
  code?: string;
  beschreibung?: string;
  einheit: LeistungEinheit;
  stundensatz?: number;
  ist_produktiv: boolean;
  ist_bezahlt: boolean;
  kategorie: Kategorie4Quadrant;
  ist_standard: boolean;
  is_active: boolean;
  created_at: string;
}

export type NotizSichtbarkeit = 'intern' | 'kundenrelevant';

export interface Zeitbuchung {
  id: string;
  tenant_id: string;
  user_id: string;
  auftrag_id: string;
  auftrag_leistung_id?: string;
  zeiteintrag_id?: string;
  kolonne_id?: string;
  start_zeit: string;
  end_zeit?: string;
  notiz?: string;
  intern_notiz?: string;
  kunden_leistungsbeschreibung?: string;
  is_storniert: boolean;
  created_at: string;
  /** lesende Anreicherung aus dem Backend */
  auftrag_name?: string;
  leistung_name?: string;
  ist_produktiv?: boolean;
  ist_bezahlt?: boolean;
  unproduktiv_grund?: string | null;
  start_gps_lat?: number | null;
  start_gps_lng?: number | null;
  start_gps_accuracy_m?: number | null;
  start_gps_status?: GpsStatus | string | null;
  start_gps_source_hint?: GpsSourceHint | string | null;
  start_gps_platform?: GpsPlatform | string | null;
  start_gps_zone_status?: GpsZoneStatus | string | null;
  start_distance_to_target_m?: number | null;
  start_matched_standort_id?: string | null;
  end_gps_lat?: number | null;
  end_gps_lng?: number | null;
  end_gps_accuracy_m?: number | null;
  end_gps_status?: GpsStatus | string | null;
  end_gps_source_hint?: GpsSourceHint | string | null;
  end_gps_platform?: GpsPlatform | string | null;
  end_gps_zone_status?: GpsZoneStatus | string | null;
  end_distance_to_target_m?: number | null;
  end_matched_standort_id?: string | null;
  gps_redacted?: boolean;
}

/** Body für POST /zeitbuchungen — ohne auftrag_id läuft die Buchung auf den internen Sammelauftrag */
export interface ZeitbuchungStartPayload extends GpsCaptureFields {
  auftrag_id?: string;
  auftrag_leistung_id?: string;
  modus: BuchungsModus;
  kolonne_id?: string;
  mitglieder_ids?: string[];
  start?: string;
  notiz?: string;
  intern_notiz?: string;
  kunden_leistungsbeschreibung?: string;
  sichtbarkeit?: NotizSichtbarkeit;
  ist_produktiv?: boolean;
  ist_bezahlt?: boolean;
  unproduktiv_grund?: string | null;
}

export interface ZeitbuchungBeendenPayload extends GpsCaptureFields {
  end?: string | null;
}

export interface ZeitbuchungUmstempelnPayload extends GpsCaptureFields {
  auftrag_id: string | null;
  auftrag_leistung_id?: string | null;
  modus?: BuchungsModus;
  kolonne_id?: string;
  mitglieder_ids?: string[];
  start?: string;
  notiz?: string;
  intern_notiz?: string;
  kunden_leistungsbeschreibung?: string;
  sichtbarkeit?: NotizSichtbarkeit;
  ist_produktiv?: boolean;
  ist_bezahlt?: boolean;
  unproduktiv_grund?: string | null;
}

export interface AuftragCreatePayload {
  name: string;
  nummer?: string;
  beschreibung?: string;
  kunde?: string;
  adresse?: string;
  start_datum?: string;
  ende_datum?: string;
  budget_stunden?: number;
  kolonne_id?: string;
  standort?: {
    name?: string;
    adresse?: string | null;
    lat: number;
    lng: number;
    radius_green_m?: number | null;
    radius_yellow_m?: number | null;
    is_primary?: boolean;
  };
}

/** Body für PATCH /auftraege/{id}/status */
export interface AuftragStatusPayload {
  status: ProjectStatus;
}

export interface LeistungCreatePayload {
  name: string;
  code?: string;
  beschreibung?: string;
  einheit: LeistungEinheit;
  stundensatz?: number;
  ist_produktiv?: boolean;
  ist_bezahlt?: boolean;
  ist_standard: boolean;
}
