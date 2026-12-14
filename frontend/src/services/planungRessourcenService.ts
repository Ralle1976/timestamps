/**
 * Planung-API: Stammdaten (MS 9) — Qualifikationskatalog, Ressourcen
 * (Mitarbeiter, Maschinen, Externe) samt Qualifikationen, Stundensätzen und
 * Sperrzeiten. Vertragsdokument: timestamps/docs/features/ms9-ressourcenplaner.md,
 * Abschnitt 5. Ressourcen und Qualifikationen werden nicht gelöscht, sondern
 * über ist_aktiv deaktiviert — deshalb gibt es hier keinen DELETE dafür.
 */

import apiClient from './api';
import { buildQuery } from './planungService';
import type {
  MitarbeiterSync,
  PlanQualifikation,
  PlanQualifikationIn,
  Ressource,
  RessourceDetail,
  RessourceFilter,
  RessourceIn,
  RessourcePatch,
  RessourceQualifikation,
  RessourceQualifikationIn,
  RessourceSperrzeit,
  RessourceSperrzeitIn,
  RessourceStundensatz,
  RessourceStundensatzIn,
} from '../types/planung';

const BASE = '/planung';

// ===== Qualifikationskatalog =====

export async function listPlanQualifikationen(): Promise<PlanQualifikation[]> {
  const { data } = await apiClient.get<PlanQualifikation[]>(`${BASE}/qualifikationen`);
  return data;
}

export async function createPlanQualifikation(data: PlanQualifikationIn): Promise<PlanQualifikation> {
  const { data: antwort } = await apiClient.post<PlanQualifikation>(`${BASE}/qualifikationen`, data);
  return antwort;
}

export async function patchPlanQualifikation(id: string, data: Partial<PlanQualifikationIn>): Promise<PlanQualifikation> {
  const { data: antwort } = await apiClient.patch<PlanQualifikation>(`${BASE}/qualifikationen/${id}`, data);
  return antwort;
}

// ===== Ressourcen =====

export async function listRessourcen(filter: RessourceFilter = {}): Promise<Ressource[]> {
  const { data } = await apiClient.get<Ressource[]>(`${BASE}/ressourcen${buildQuery(filter)}`);
  return data;
}

export async function createRessource(data: RessourceIn): Promise<Ressource> {
  const { data: antwort } = await apiClient.post<Ressource>(`${BASE}/ressourcen`, data);
  return antwort;
}

/** Ressource inklusive Stundensätze und Sperrzeiten. */
export async function getRessource(id: string): Promise<RessourceDetail> {
  const { data } = await apiClient.get<RessourceDetail>(`${BASE}/ressourcen/${id}`);
  return data;
}

export async function patchRessource(id: string, data: RessourcePatch): Promise<RessourceDetail> {
  const { data: antwort } = await apiClient.patch<RessourceDetail>(`${BASE}/ressourcen/${id}`, data);
  return antwort;
}

/**
 * Legt für jeden Mitarbeiter ohne Ressource eine an und liefert die Anzahl
 * der Neuen. Der Body bestaetigt: true ist Pflicht — ein blinder Aufruf legt
 * nichts an; deshalb fragt die Oberfläche vorher nach.
 */
export async function syncMitarbeiter(): Promise<MitarbeiterSync> {
  const { data } = await apiClient.post<MitarbeiterSync>(`${BASE}/ressourcen/mitarbeiter/sync`, {
    bestaetigt: true,
  });
  return data;
}

// ===== Unterressourcen (Qualifikationen, Stundensätze, Sperrzeiten) =====

/** Nochmals dieselbe Qualifikation zuweisen → 409. */
export async function addRessourceQualifikation(
  id: string,
  data: RessourceQualifikationIn
): Promise<RessourceQualifikation> {
  const { data: antwort } = await apiClient.post<RessourceQualifikation>(
    `${BASE}/ressourcen/${id}/qualifikationen`,
    data
  );
  return antwort;
}

/** qualifikationId ist die ID der Qualifikation (eindeutig je Ressource). */
export async function removeRessourceQualifikation(id: string, qualifikationId: string): Promise<void> {
  await apiClient.delete(`${BASE}/ressourcen/${id}/qualifikationen/${qualifikationId}`);
}

/** Ein Satz, der einen bestehenden überlappt → 409. */
export async function addRessourceStundensatz(
  id: string,
  data: RessourceStundensatzIn
): Promise<RessourceStundensatz> {
  const { data: antwort } = await apiClient.post<RessourceStundensatz>(
    `${BASE}/ressourcen/${id}/stundensaetze`,
    data
  );
  return antwort;
}

export async function removeRessourceStundensatz(id: string, satzId: string): Promise<void> {
  await apiClient.delete(`${BASE}/ressourcen/${id}/stundensaetze/${satzId}`);
}

/** Eine Bezeichnung bei typ = abwesenheit → 422. */
export async function addRessourceSperrzeit(
  id: string,
  data: RessourceSperrzeitIn
): Promise<RessourceSperrzeit> {
  const { data: antwort } = await apiClient.post<RessourceSperrzeit>(
    `${BASE}/ressourcen/${id}/sperrzeiten`,
    data
  );
  return antwort;
}

export async function removeRessourceSperrzeit(id: string, sperrzeitId: string): Promise<void> {
  await apiClient.delete(`${BASE}/ressourcen/${id}/sperrzeiten/${sperrzeitId}`);
}
