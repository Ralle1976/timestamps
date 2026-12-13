/**
 * Mitarbeiter & Rollen Service (/mitarbeiter)
 */
import apiClient from './api';
import type { ErfassungsModus, UserRole } from '../types';

export interface MitarbeiterSummary {
  id: string;
  email: string;
  name: string;
  vorname?: string | null;
  nachname?: string | null;
  personalnummer?: string | null;
  abteilung?: string | null;
  rolle: UserRole;
  kolonne_id?: string | null;
  erfasst_eigene_zeit: boolean;
  erfassungsmodus?: ErfassungsModus;
  is_active: boolean;
  created_at?: string | null;
}

export interface CreateMitarbeiterPayload {
  vorname: string;
  nachname: string;
  email: string;
  password: string;
  rolle: UserRole;
  kolonne_id?: string | null;
  personalnummer?: string | null;
  abteilung?: string | null;
  erfasst_eigene_zeit?: boolean;
  erfassungsmodus?: ErfassungsModus;
}

export interface UpdateMitarbeiterPayload {
  vorname?: string;
  nachname?: string;
  rolle?: UserRole;
  kolonne_id?: string | null;
  clear_kolonne?: boolean;
  personalnummer?: string | null;
  abteilung?: string | null;
  erfasst_eigene_zeit?: boolean;
  erfassungsmodus?: ErfassungsModus;
  is_active?: boolean;
}

export async function getMitarbeiterListe(includeInactive = false): Promise<MitarbeiterSummary[]> {
  const response = await apiClient.get<MitarbeiterSummary[]>('/mitarbeiter', {
    params: includeInactive ? { include_inactive: true } : undefined,
  });
  return response.data;
}

export async function createMitarbeiter(
  payload: CreateMitarbeiterPayload
): Promise<MitarbeiterSummary> {
  const response = await apiClient.post<MitarbeiterSummary>('/mitarbeiter', payload);
  return response.data;
}

export async function updateMitarbeiter(
  id: string,
  payload: UpdateMitarbeiterPayload
): Promise<MitarbeiterSummary> {
  const response = await apiClient.patch<MitarbeiterSummary>(`/mitarbeiter/${id}`, payload);
  return response.data;
}
