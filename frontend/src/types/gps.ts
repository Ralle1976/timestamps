/**
 * GPS & OpenStreetMap Add-on Types (Frontend <-> /api/v1/gps/* & /settings/gps & /auftraege/*)
 */

export type GpsModus = 'aus' | 'optional' | 'aussendienst_pflicht' | 'immer_pflicht_mit_consent';

export type GpsStatus =
  | 'captured_high_accuracy'
  | 'captured_coarse_or_fused'
  | 'permission_denied'
  | 'signal_unavailable'
  | 'timeout'
  | 'not_supported'
  | 'skipped_by_user'
  | 'disabled_by_policy';

export type GpsSourceHint = 'gnss_candidate' | 'fused_or_network_possible' | 'unavailable';

export type GpsPlatform = 'android' | 'ios' | 'desktop';

export type GpsZoneStatus = 'green' | 'yellow' | 'red' | 'uncertain_accuracy' | 'unknown';

export interface GpsCaptureFields {
  gps_lat?: number | null;
  gps_lng?: number | null;
  gps_accuracy_m?: number | null;
  gps_status?: GpsStatus | null;
  gps_source_hint?: GpsSourceHint | null;
  gps_platform?: GpsPlatform | null;
  gps_consent?: boolean;
  gps_zweck?: string | null;
}

export interface GpsSettings {
  gps_addon_aktiv: boolean;
  gps_modus: GpsModus;
  gps_default_radius_green_m: number;
  gps_default_radius_yellow_m: number;
  gps_max_accuracy_m: number;
  gps_retention_days: number;
  gps_sichtbar_admin: boolean;
  gps_sichtbar_zentral_hr: boolean;
  gps_sichtbar_abteilungsleiter: boolean;
  gps_sichtbar_mitarbeiter_eigene: boolean;
  updated_at?: string | null;
}

export type GpsSettingsRequest = Omit<GpsSettings, 'updated_at'>;

export interface GpsPolicy {
  gps_addon_aktiv: boolean;
  gps_modus: GpsModus;
  effective_enabled: boolean;
  default_radius_green_m: number;
  default_radius_yellow_m: number;
  max_accuracy_m: number;
  can_view_own_map: boolean;
  can_view_team_map: boolean;
}

export interface AuftragStandort {
  id: string;
  tenant_id: string;
  auftrag_id: string;
  name: string;
  adresse?: string | null;
  lat: number;
  lng: number;
  radius_green_m?: number | null;
  radius_yellow_m?: number | null;
  is_primary: boolean;
  is_active: boolean;
  created_at: string;
}

export interface AuftragStandortCreatePayload {
  name: string;
  adresse?: string | null;
  lat: number;
  lng: number;
  radius_green_m?: number | null;
  radius_yellow_m?: number | null;
  is_primary?: boolean;
}

export interface AuftragStandortUpdatePayload {
  name?: string;
  adresse?: string | null;
  lat?: number;
  lng?: number;
  radius_green_m?: number | null;
  radius_yellow_m?: number | null;
  is_primary?: boolean;
  clear_radii?: boolean;
}

export interface GeocodeResultItem {
  display_name: string;
  lat: number;
  lng: number;
  osm_type?: string | null;
  osm_id?: string | null;
}

export interface GeocodeSearchResponse {
  results: GeocodeResultItem[];
  service_reachable: boolean;
  message?: string | null;
}

export interface GpsSchichtStandortItem {
  id: string;
  auftrag_id: string;
  auftrag_name: string;
  name: string;
  adresse?: string | null;
  lat: number;
  lng: number;
  effective_radius_green_m: number;
  effective_radius_yellow_m: number;
  is_primary: boolean;
}

export interface GpsWegpunktItem {
  id: string;
  quelle: 'zeiteintrag' | 'zeitbuchung_start' | 'zeitbuchung_ende';
  ereignis_typ: string;
  timestamp: string;
  auftrag_id?: string | null;
  auftrag_name?: string | null;
  notiz?: string | null;
  gps_lat?: number | null;
  gps_lng?: number | null;
  gps_accuracy_m?: number | null;
  gps_status?: GpsStatus | string | null;
  gps_source_hint?: GpsSourceHint | string | null;
  gps_platform?: GpsPlatform | string | null;
  gps_zone_status?: GpsZoneStatus | string | null;
  distance_to_target_m?: number | null;
  matched_standort_id?: string | null;
  matched_standort_name?: string | null;
  segment_distance_from_prev_m?: number | null;
  fused_warning: boolean;
  gps_redacted: boolean;
  event_timezone?: string | null;
}

export interface GpsSchichtAuswertung {
  user_id: string;
  user_name: string;
  abteilung?: string | null;
  von: string;
  bis: string;
  gps_addon_aktiv: boolean;
  gps_modus: GpsModus;
  gps_sichtbar: boolean;
  gps_redacted: boolean;
  max_accuracy_m: number;
  default_radius_green_m: number;
  default_radius_yellow_m: number;
  wegpunkte: GpsWegpunktItem[];
  standorte: GpsSchichtStandortItem[];
  total_route_distance_m: number;
  fused_warning_count: number;
  zone_summary: Record<string, number>;
}
