/**
 * Mitarbeiter & Rollen Service (/mitarbeiter)
 */
import apiClient from './api';
import type { ErfassungsModus, UserRole } from '../types';

export interface BerechtigungsProfil {
  mitarbeiter_lesen: 'alle' | 'abteilung' | 'kolonne' | 'keine';
  mitarbeiter_bearbeiten: boolean;
  zeitmodelle_bearbeiten: boolean;
  auftraege_sichtbarkeit: 'alle' | 'abteilung' | 'kolonne' | 'eigene';
  auftraege_bearbeiten: boolean;
  auswertung_sichtbarkeit: 'mandant' | 'abteilung' | 'kolonne' | 'eigene' | 'keine';
  auswertung_export: boolean;
  lohn_auszahlung_buchen: boolean;
  konten_historie_sehen: boolean;
  merkmale_verwalten: boolean;
  api_schluessel_verwalten: boolean;
  audit_lesen: boolean;
}

export interface MitarbeiterSummary {
  id: string;
  email: string;
  name: string;
  vorname?: string | null;
  nachname?: string | null;
  namenskuerzel?: string | null;
  personalnummer?: string | null;
  abteilung?: string | null;
  stammabteilung?: string | null;
  qualifikation_id?: string | null;
  telefon?: string | null;
  eintrittsdatum?: string | null;
  austrittsdatum?: string | null;
  email_privat?: string | null;
  telefon_privat?: string | null;
  rolle: UserRole;
  kolonne_id?: string | null;
  erfasst_eigene_zeit: boolean;
  erfassungsmodus?: ErfassungsModus;
  berechtigungen_json?: Partial<BerechtigungsProfil> | null;
  effektive_berechtigungen?: BerechtigungsProfil | null;
  hat_foto?: boolean;
  foto_einwilligung_am?: string | null;
  is_active: boolean;
  created_at?: string | null;
}

export interface VoraussetzungenResponse {
  zeitmodelle_count: number;
  qualifikationen_count: number;
  kolonnen_count: number;
  abteilungen: string[];
  bereit: boolean;
}

export interface MitarbeiterHistorieEntry {
  id: string;
  tenant_id: string;
  mitarbeiter_id: string;
  kategorie:
    | 'beschaeftigung'
    | 'qualifikation'
    | 'abteilung'
    | 'stammabteilung'
    | 'rolle'
    | 'erfassungsmodus';
  aktion: 'eintritt' | 'austritt' | 'wiedereintritt' | 'wechsel';
  alter_wert?: string | null;
  neuer_wert?: string | null;
  gueltig_ab?: string | null;
  gueltig_bis?: string | null;
  grund?: string | null;
  actor_user_id?: string | null;
  created_at?: string | null;
}

export interface CreateMitarbeiterPayload {
  vorname: string;
  nachname: string;
  email: string;
  password: string;
  rolle: UserRole;
  kolonne_id?: string | null;
  qualifikation_id?: string | null;
  namenskuerzel?: string | null;
  personalnummer?: string | null;
  abteilung?: string | null;
  stammabteilung?: string | null;
  telefon?: string | null;
  eintrittsdatum?: string | null;
  austrittsdatum?: string | null;
  email_privat?: string | null;
  telefon_privat?: string | null;
  erfasst_eigene_zeit?: boolean;
  erfassungsmodus?: ErfassungsModus;
  berechtigungen_json?: Partial<BerechtigungsProfil> | null;
  zeitmodell_id?: string | null;
  zeitmodell_gueltig_ab?: string | null;
}

export interface UpdateMitarbeiterPayload {
  vorname?: string;
  nachname?: string;
  namenskuerzel?: string | null;
  rolle?: UserRole;
  kolonne_id?: string | null;
  clear_kolonne?: boolean;
  qualifikation_id?: string | null;
  clear_qualifikation?: boolean;
  personalnummer?: string | null;
  abteilung?: string | null;
  stammabteilung?: string | null;
  telefon?: string | null;
  eintrittsdatum?: string | null;
  austrittsdatum?: string | null;
  email_privat?: string | null;
  telefon_privat?: string | null;
  erfasst_eigene_zeit?: boolean;
  erfassungsmodus?: ErfassungsModus;
  berechtigungen_json?: Partial<BerechtigungsProfil> | null;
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

export async function getMitarbeiterVoraussetzungen(): Promise<VoraussetzungenResponse> {
  const response = await apiClient.get<VoraussetzungenResponse>('/mitarbeiter/voraussetzungen');
  return response.data;
}

export async function getMitarbeiterHistorie(
  mitarbeiterId: string
): Promise<MitarbeiterHistorieEntry[]> {
  const response = await apiClient.get<MitarbeiterHistorieEntry[]>(
    `/mitarbeiter/${mitarbeiterId}/historie`
  );
  return response.data;
}

export async function updateMitarbeiterBerechtigungen(
  mitarbeiterId: string,
  berechtigungenJson: Partial<BerechtigungsProfil> | null
): Promise<MitarbeiterSummary> {
  const response = await apiClient.put<MitarbeiterSummary>(
    `/mitarbeiter/${mitarbeiterId}/berechtigungen`,
    { berechtigungen_json: berechtigungenJson }
  );
  return response.data;
}

export async function uploadMitarbeiterFoto(
  mitarbeiterId: string,
  file: File,
  einwilligungBestaetigt = true
): Promise<MitarbeiterSummary> {
  const form = new FormData();
  form.append('file', file);
  form.append('einwilligung_bestaetigt', einwilligungBestaetigt ? 'true' : 'false');
  const response = await apiClient.post<MitarbeiterSummary>(
    `/mitarbeiter/${mitarbeiterId}/foto`,
    form,
    { headers: { 'Content-Type': 'multipart/form-data' } }
  );
  return response.data;
}

export async function deleteMitarbeiterFoto(
  mitarbeiterId: string
): Promise<MitarbeiterSummary> {
  const response = await apiClient.delete<MitarbeiterSummary>(
    `/mitarbeiter/${mitarbeiterId}/foto`
  );
  return response.data;
}

export async function fetchMitarbeiterFotoBlob(mitarbeiterId: string): Promise<Blob> {
  const response = await apiClient.get<Blob>(`/mitarbeiter/${mitarbeiterId}/foto`, {
    responseType: 'blob',
  });
  return response.data;
}
