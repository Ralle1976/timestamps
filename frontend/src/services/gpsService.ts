/**
 * GPS & OpenStreetMap Service
 * Admin-Konfiguration, Mitarbeiter-Policy, Nominatim-Geocoding,
 * Mehrfach-Standorte pro Auftrag sowie Schicht-Wegpunkt-Auswertung.
 */
import apiClient from './api';
import type {
  AuftragStandort,
  AuftragStandortCreatePayload,
  AuftragStandortUpdatePayload,
  GeocodeSearchResponse,
  GpsPolicy,
  GpsSchichtAuswertung,
  GpsSettings,
  GpsSettingsRequest,
} from '../types';

export async function fetchGpsSettings(): Promise<GpsSettings> {
  const { data } = await apiClient.get<GpsSettings>('/settings/gps');
  return data;
}

export async function saveGpsSettings(payload: GpsSettingsRequest): Promise<GpsSettings> {
  const { data } = await apiClient.put<GpsSettings>('/settings/gps', payload);
  return data;
}

export async function fetchGpsPolicy(): Promise<GpsPolicy> {
  const { data } = await apiClient.get<GpsPolicy>('/gps/policy');
  return data;
}

export async function fetchSchichtAuswertung(
  params?: {
    user_id?: string;
    von_datum?: string;
    bis_datum?: string;
  },
  options?: { signal?: AbortSignal }
): Promise<GpsSchichtAuswertung> {
  const { data } = await apiClient.get<GpsSchichtAuswertung>('/gps/schicht-auswertung', {
    params,
    ...(options?.signal ? { signal: options.signal } : {}),
  });
  return data;
}

export async function geocodeAddress(query: string, limit = 5): Promise<GeocodeSearchResponse> {
  const { data } = await apiClient.get<GeocodeSearchResponse>('/auftraege/geocode', {
    params: { q: query, limit },
  });
  return data;
}

export async function listAuftragStandorte(auftragId: string): Promise<AuftragStandort[]> {
  const { data } = await apiClient.get<AuftragStandort[]>(`/auftraege/${auftragId}/standorte`);
  return data;
}

export async function createAuftragStandort(
  auftragId: string,
  payload: AuftragStandortCreatePayload
): Promise<AuftragStandort> {
  const { data } = await apiClient.post<AuftragStandort>(
    `/auftraege/${auftragId}/standorte`,
    payload
  );
  return data;
}

export async function updateAuftragStandort(
  auftragId: string,
  standortId: string,
  payload: AuftragStandortUpdatePayload
): Promise<AuftragStandort> {
  const { data } = await apiClient.patch<AuftragStandort>(
    `/auftraege/${auftragId}/standorte/${standortId}`,
    payload
  );
  return data;
}

export async function deleteAuftragStandort(
  auftragId: string,
  standortId: string
): Promise<void> {
  await apiClient.delete(`/auftraege/${auftragId}/standorte/${standortId}`);
}
