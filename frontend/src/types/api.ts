/**
 * API Request/Response Types
 * Types for communication with the FastAPI backend.
 *
 * Alle Typen sind gegen die echten Response-Modelle des Backends
 * verifiziert (app/models/schemas.py + routers/): Listen-Endpoints
 * liefern plain Arrays, keine Envelopes.
 */

import { TimeEntryType, ApplicationType, ApplicationStatus, UserRole, ErfassungsModus } from './database';

// ===== Authentication (Contract: self-hosted auth router /api/v1/auth/*) =====
import type {
  GpsCaptureFields,
  GpsPlatform,
  GpsSourceHint,
  GpsStatus,
  GpsZoneStatus,
} from './gps';

export interface LoginRequest {
  email: string;
  password: string;
  /** Nur nötig, wenn die E-Mail mandanten-übergreifend mehrdeutig ist (Backend: 400). */
  tenant_slug?: string;
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: 'bearer';
  user: AuthUser;
}

export interface RefreshRequest {
  refresh_token: string;
}

export interface ChangePasswordRequest {
  old_password: string;
  new_password: string;
}

// ===== Password Reset (Contract: self-hosted auth router, public) =====
export interface PasswordResetRequest {
  email: string;
  tenant_slug?: string;
}

export interface PasswordResetConfirmRequest {
  token: string;
  new_password: string;
}

/** Response von password-reset-request (202) und password-reset-confirm (200). */
export interface PasswordResetResponse {
  message: string;
}

/**
 * User-Objekt aus der DB (GET /auth/me bzw. login/refresh-Response).
 * rolle ist DB-Wahrheit — keine client-seitig editierbaren Metadaten mehr.
 */
export type SupportedLocale = 'de' | 'en' | 'pl' | 'tr' | 'el' | 'ar';

export interface AuthUser {
  id: string;
  email: string;
  vorname: string;
  nachname: string;
  rolle: UserRole;
  tenant_id: string;
  kolonne_id?: string;
  /** Stempel-Zugang (v2 MS 1): false blendet "Meine Zeit" aus (strict check). */
  erfasst_eigene_zeit: boolean;
  /** Exklusiver Erfassungsmodus (entweder Kommen/Gehen ODER Auftragsbezogen/Kolonne/Multikolonne). */
  erfassungsmodus?: ErfassungsModus;
  /** Haupt-Kolonne + ORG-014-Mitgliedschaften; >1 = Multikolonne. */
  kolonnen?: string[];
  preferred_locale?: SupportedLocale;
}

/** Anzeigename "Vorname Nachname" mit Fallback auf die E-Mail. */
export function displayName(user: AuthUser): string {
  const name = [user.vorname, user.nachname].filter(Boolean).join(' ').trim();
  return name || user.email;
}

/** Verwaltungs-Rollen landen im Cockpit, Stempel-Rollen in "Meine Zeit". */
export function isBackofficeRolle(rolle: UserRole | null | undefined): boolean {
  return rolle === 'admin' || rolle === 'disponent' || rolle === 'projektleiter'
    || rolle === 'sachbearbeiter_lohn' || rolle === 'pruefer_readonly';
}

/**
 * Strikte Rollentrennung (Spiegel von app/models/rollen.py):
 * Flag UND weder admin noch pruefer_readonly. Administratoren verwalten
 * andere Mitarbeiter und stempeln strikt ueber ein eigenes Mitarbeiter-Konto.
 */
export function darfStempeln(
  rolle: UserRole | null | undefined,
  erfasstEigeneZeit: boolean | null | undefined
): boolean {
  if (erfasstEigeneZeit !== true) return false;
  return rolle !== 'admin' && rolle !== 'pruefer_readonly';
}

export function startrouteFor(user: AuthUser | null): string {
  return isBackofficeRolle(user?.rolle) ? '/cockpit' : '/dashboard';
}

export interface MeineStempelEinstellungenResponse {
  erfasst_eigene_zeit: boolean;
  darf_stempeln: boolean;
  ist_readonly: boolean;
}

export interface MeineZeitStatusResponse {
  erfasst_eigene_zeit: boolean;
  darf_stempeln: boolean;
  ist_readonly: boolean;
  status: 'ruht' | 'laeuft' | 'pause';
  letzter_eintrag_typ: string | null;
  letzter_eintrag_am: string | null;
  heute_eintraege: number;
  offener_vortag_eintrag_id?: string | null;
  offener_vortag_am?: string | null;
  rundung_einstellung?: string;
}

export interface KolonneStempelRequest {
  kolonne_id: string;
  typ: TimeEntryType;
  mitglieder_ids?: string[];
  alle_mitglieder?: boolean;
  auftrag_id?: string;
  notiz?: string;
}

export interface KolonneStempelErgebnisItem {
  mitarbeiter_id: string;
  name: string;
  ergebnis: 'gebucht' | 'uebersprungen' | 'abgelehnt';
  grund?: string | null;
}

export interface KolonneStempelResponse {
  kolonne_id: string;
  typ: string;
  gebucht_anzahl: number;
  uebersprungen_anzahl: number;
  abgelehnt_anzahl: number;
  details: KolonneStempelErgebnisItem[];
}

export const ROLE_LABELS: Record<UserRole, string> = {
  admin: 'Administrator',
  kolonnenführer: 'Kolonnenführer',
  mitarbeiter: 'Mitarbeiter',
  disponent: 'Disponent',
  projektleiter: 'Projektleitung',
  sachbearbeiter_lohn: 'Sachbearbeitung Lohn',
  pruefer_readonly: 'Prüfer (read-only)',
};

// ===== Time Entry (Contract: routers/zeiterfassung_secure.py) =====
export interface ClockInRequest extends GpsCaptureFields {
  typ: TimeEntryType;
  auftrag_id?: string;
  kolonne_id?: string;
  notiz?: string;
  occurred_at_utc?: string;
  client_sent_at_utc?: string;
  event_timezone?: string;
}

export interface ClockInResponse {
  id: string;
  typ: TimeEntryType;
  timestamp: string;
  timestamp_gerundet?: string;
  notiz?: string;
  differenz_sekunden?: number;
  auftrag_id?: string;
  kolonne_id?: string;
  occurred_at_utc?: string;
  server_received_at_utc?: string;
  client_clock_drift_sec?: number;
  /** Additiv (Wave 6): Warnung bei abweichender Geräteuhr; Block liefert 422. */
  clock_drift_warnung?: string | null;
  gps_status?: GpsStatus | string | null;
  gps_zone_status?: GpsZoneStatus | string | null;
  distance_to_target_m?: number | null;
  gps_accuracy_m?: number | null;
  gps_source_hint?: GpsSourceHint | string | null;
  gps_platform?: GpsPlatform | string | null;
  matched_standort_id?: string | null;
  event_timezone?: string | null;
}


/**
 * ZeitEintragResponse (schemas.py). user_id/is_manual/created_at sind
 * optional getypt, damit die UI robust bleibt, wenn das Response-Modell
 * serverseitig angepasst wird.
 */
export interface ZeitEntry {
  id: string;
  typ: TimeEntryType;
  timestamp: string;
  timestamp_gerundet?: string;
  notiz?: string;
  auftrag_id?: string;
  kolonne_id?: string;
  user_id?: string;
  is_manual?: boolean;
  created_at?: string;
  /** GoBD-Provenienz (MS3): stempel | manuell | geklont | korrektur */
  herkunft?: string;
  geklont_von_zeiteintrag_id?: string;
  korrektur_von_id?: string;
  erstellt_von_user_id?: string;
  gps_lat?: number | null;
  gps_lng?: number | null;
  gps_accuracy_m?: number | null;
  gps_status?: GpsStatus | string | null;
  gps_source_hint?: GpsSourceHint | string | null;
  gps_platform?: GpsPlatform | string | null;
  gps_zone_status?: GpsZoneStatus | string | null;
  distance_to_target_m?: number | null;
  matched_standort_id?: string | null;
  gps_redacted?: boolean;
  event_timezone?: string | null;
}

// GET /zeiterfassung/history liefert List[ZeitEintragResponse] (plain Array)
export type TimeEntryListResponse = ZeitEntry[];

export interface HistoryParams {
  von_datum?: string;
  bis_datum?: string;
  typ?: TimeEntryType;
  limit?: number;
  offset?: number;
}

/**
 * Client-seitig aus der History abgeleitete Statistiken.
 * Es gibt KEINEN /stats-Endpoint im Backend (alter Service rief Fantasie-Pfade auf).
 */
export interface DashboardStats {
  today_hours: number;
  today_work_hours: number;
  today_pause_hours: number;
  week_hours: number;
  month_hours: number;
  current_status: 'checked_in' | 'checked_out' | 'on_break';
}

// ===== Team/Kolonne (Contract: routers/kolonnen.py, KolonneResponse) =====
export interface KolonneResponse {
  id: string;
  name: string;
  beschreibung?: string;
  kolonnenführer_id?: string;
  is_active: boolean;
  created_at: string;
}

// GET /kolonnen liefert List[KolonneResponse] (plain Array)
export type KolonneListResponse = KolonneResponse[];

export interface CreateKolonneRequest {
  name: string;
  beschreibung?: string;
  kolonnenführer_id?: string;
}

// GET /kolonnen/{id}/members ist als List[dict] deklariert — Felder
// defensiv optional, bis das Backend ein festes Schema liefert.
export interface KolonneMember {
  id?: string;
  user_id?: string;
  mitarbeiter_id?: string;
  name?: string;
  email?: string;
  rolle?: string;
  ist_haupt?: boolean;
}

// ===== Projects/Aufträge =====
export interface AuftragListResponse {
  items: AuftragWithDetails[];
  total: number;
}

export interface AuftragWithDetails {
  id: string;
  name: string;
  nummer?: string;
  beschreibung?: string;
  kunde?: string;
  status: string;
  budget_stunden?: number;
  used_hours?: number;
}

// ===== Anträge (Contract: routers/antraege.py, AntragResponse) =====
export interface CreateAntragRequest {
  typ: ApplicationType;
  von_datum: string;
  bis_datum: string;
  grund?: string;
}

export interface AntragResponse {
  id: string;
  user_id?: string | null;
  mitarbeiter_name?: string | null;
  typ: ApplicationType;
  von_datum: string;
  bis_datum: string;
  dauer_stunden?: number;
  grund?: string;
  status: ApplicationStatus;
  genehmigt_von?: string;
  genehmigt_am?: string;
  ablehnungsgrund?: string;
  gegenvorschlag_von_datum?: string | null;
  gegenvorschlag_bis_datum?: string | null;
  gegenvorschlag_typ?: ApplicationType | null;
  gegenvorschlag_grund?: string | null;
  gegenvorschlag_von?: string | null;
  gegenvorschlag_am?: string | null;
  created_at: string;
}

// GET /antraege liefert List[AntragResponse] (plain Array)
export type AntragListResponse = AntragResponse[];

export interface ApproveAntragRequest {
  status: 'genehmigt' | 'abgelehnt';
  ablehnungsgrund?: string;
}

export interface AntragGegenvorschlagRequest {
  von_datum: string;
  bis_datum: string;
  typ: ApplicationType;
  grund: string;
}

export interface GegenvorschlagAblehnenRequest {
  grund: string;
}

export interface VorschauTageParams {
  von_datum: string;
  bis_datum: string;
  typ?: ApplicationType;
  region?: string;
  mitarbeiter_id?: string;
}

export interface VorschauTageFeiertag {
  datum: string;
  bezeichnung: string;
  halber_tag?: boolean;
}

export interface VorschauTageResponse {
  von_datum: string;
  bis_datum: string;
  typ?: ApplicationType;
  region?: string | null;
  arbeitstage?: number;
  arbeitstage_netto?: number;
  kalendertage?: number;
  kalender_tage?: number;
  feiertage_anzahl?: number;
  feiertage_im_zeitraum?: VorschauTageFeiertag[];
  abzug_tage?: number;
  betriebsferien_tage?: number;
  geschaetzte_stunden?: number;
  zeitmodell_name?: string | null;
  wochen_arbeitstage?: number | number[] | null;
  wochenenden_anzahl?: number;
}

// ===== Settings (Contract: /settings/*, nur Admin) =====
export type SmtpSecurity = 'starttls' | 'ssl' | 'none';

/** GET/PUT /settings/mail. Bei quelle "server" gelten die Server-Defaults (Felder null/false). */
export interface MailSettings {
  quelle: 'mandant' | 'server';
  smtp_host: string | null;
  smtp_port: number | null;
  smtp_user: string | null;
  smtp_from: string | null;
  smtp_security: SmtpSecurity | null;
  passwort_gesetzt: boolean;
  updated_at: string | null;
  /** Ob der Server unverschlüsselten Versand akzeptiert (nur bei internem Mailserver). */
  unverschluesselt_erlaubt: boolean;
}

/** Body für PUT /settings/mail und POST /settings/mail/test. */
export interface MailSettingsRequest {
  smtp_host: string;
  smtp_port: number;
  /** Leer, wenn der Mailserver keine Anmeldung verlangt. */
  smtp_user: string;
  smtp_from: string;
  smtp_security: SmtpSecurity;
  /**
   * Weglassen = gespeichertes Passwort behalten, aber nur bei unverändertem Server,
   * Benutzer und Verschlüsselung (sonst verlangt der Server eine Neueingabe). "" = löschen.
   * Wird nie zurückgegeben.
   */
  smtp_password?: string;
}

/** POST /settings/mail/test (200): Test-Mail an die eigene Admin-Adresse. */
export interface MailTestResponse {
  message: string;
}

/** GET/PUT /settings/mindestlohn. Beträge als Dezimal-Strings ("13.90"). */
export interface MindestlohnSettings {
  mindestlohn_eur: string | null;
  wirksam_eur: string;
  quelle: 'mandant' | 'server';
}

/** Body für PUT /settings/mindestlohn (null = Server-Voreinstellung verwenden). */
export interface MindestlohnRequest {
  mindestlohn_eur: string | null;
}

// ===== Tenant Branding & Theme (Contract: /branding, /settings/branding) =====
export type ThemePresetKey =
  | 'bau_orange'
  | 'industrie_blau'
  | 'buero_smaragd'
  | 'obsidian_gold'
  | 'alpin_graphit';

export type UiVariantKey =
  | 'werkbank_klar'
  | 'saas_modern'
  | 'leitstand_kompakt'
  | 'kontrast_barrierefrei';

export interface UiVariantMeta {
  key: UiVariantKey;
  label: string;
  description: string;
  badge: string;
  radiusLabel: string;
  densityLabel: string;
}

export interface BrandingPaletteTokens {
  canvas: string;
  surface: string;
  surfaceSunken: string;
  border: string;
  borderStrong: string;
  text: string;
  textMuted: string;
  accent: string;
  accentHover: string;
  accentSubtle: string;
}

export interface BrandingPresetMeta {
  key: ThemePresetKey;
  label: string;
  description: string;
  light: BrandingPaletteTokens;
  dark: BrandingPaletteTokens;
}

export interface BrandingSettings {
  theme_preset: ThemePresetKey;
  brand_accent_hex: string | null;
  brand_name_override: string | null;
  ui_variant?: UiVariantKey;
  updated_at?: string | null;
}

export interface BrandingSettingsRequest {
  theme_preset: ThemePresetKey;
  brand_accent_hex: string | null;
  brand_name_override: string | null;
  ui_variant?: UiVariantKey;
}

// ===== Error Response =====
export interface APIError {
  detail: string;
  error?: string;
  status_code?: number;
}
