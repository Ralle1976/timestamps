/**
 * Zeitmodell-Service (MS 7): CRUD, Zuweisungen, Soll-Prognose.
 * CRUD nur Admin; Ueberschneidungen blockiert der DB-Trigger -> 400
 * ("Zeitraum ueberschneidet sich..."), Konfig-Validierung -> 400 (Feldliste).
 */

import { apiClient } from './api';
import type { Zeitmodell, Zuweisung, PrognoseResponse } from '../types';

export interface ZeitmodellInput {
  name: string;
  typ: Zeitmodell['typ'];
  konfiguration: Record<string, unknown>;
  is_active?: boolean;
}

export interface ZuweisungInput {
  mitarbeiter_id: string;
  gueltig_von: string;
  gueltig_bis?: string | null;
  grund?: string | null;
}

export function fetchZeitmodelle(): Promise<Zeitmodell[]> {
  return apiClient.get<Zeitmodell[]>('/zeitmodelle').then((res) => res.data);
}

export function createZeitmodell(input: ZeitmodellInput): Promise<Zeitmodell> {
  return apiClient.post<Zeitmodell>('/zeitmodelle', input).then((res) => res.data);
}

export function updateZeitmodell(
  id: string,
  patch: Partial<ZeitmodellInput>
): Promise<Zeitmodell> {
  return apiClient.put<Zeitmodell>(`/zeitmodelle/${id}`, patch).then((res) => res.data);
}

export function deleteZeitmodell(id: string): Promise<void> {
  return apiClient.delete(`/zeitmodelle/${id}`).then(() => undefined);
}

export function fetchZuweisungen(modellId: string): Promise<Zuweisung[]> {
  return apiClient
    .get<Zuweisung[]>(`/zeitmodelle/${modellId}/zuweisungen`)
    .then((res) => res.data);
}

export function createZuweisung(
  modellId: string,
  input: ZuweisungInput
): Promise<Zuweisung> {
  return apiClient
    .post<Zuweisung>(`/zeitmodelle/${modellId}/zuweisungen`, input)
    .then((res) => res.data);
}

export function fetchPrognose(
  mitarbeiterId: string,
  von: string,
  bis: string
): Promise<PrognoseResponse> {
  return apiClient
    .get<PrognoseResponse>('/zeitmodelle/prognose', {
      params: { mitarbeiter_id: mitarbeiterId, von, bis },
    })
    .then((res) => res.data);
}

export function updateZuweisung(
  zuweisungId: string,
  payload: import('../types/ms7').ZuweisungUpdatePayload
): Promise<Zuweisung> {
  return apiClient
    .patch<Zuweisung>(`/zeitmodelle/zuweisungen/${zuweisungId}`, payload)
    .then((res) => res.data);
}
