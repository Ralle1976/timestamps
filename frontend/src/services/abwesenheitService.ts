/**
 * Abwesenheit Service (MS 12)
 * DACH-Abwesenheitskatalog (Antragstypen mit Rechtshinweisen) und
 * Betriebsferien. Pfade gemäß routers/abwesenheiten.py.
 */

import apiClient from './api';

export type AbwesenheitsKategorie =
  | 'urlaub'
  | 'krank'
  | 'bildung'
  | 'schutz'
  | 'ausgleich'
  | 'sonstiges';

export interface Abwesenheitsart {
  id: string;
  tenant_id: string;
  code: string;
  bezeichnung: string;
  kategorie: AbwesenheitsKategorie;
  genehmigung_noetig: boolean;
  aktiv: boolean;
  max_tage_jahr: number | null;
  bezahlt: boolean;
  farbe: string | null;
  hinweis: string | null;
}

export interface Betriebsferien {
  id: string;
  tenant_id: string;
  von_datum: string;
  bis_datum: string;
  bezeichnung: string;
  jahr: number;
  created_at: string;
}

export interface JahresKatalog {
  katalog: Abwesenheitsart[];
  betriebsferien: Betriebsferien[];
}

export interface AbwesenheitsartCreateData {
  code: string;
  bezeichnung: string;
  kategorie: AbwesenheitsKategorie;
  genehmigung_noetig?: boolean;
  max_tage_jahr?: number | null;
  bezahlt?: boolean;
  farbe?: string | null;
  hinweis?: string | null;
}

export interface AbwesenheitsartUpdateData {
  bezeichnung?: string;
  kategorie?: AbwesenheitsKategorie;
  genehmigung_noetig?: boolean;
  aktiv?: boolean;
  max_tage_jahr?: number | null;
  bezahlt?: boolean;
  farbe?: string | null;
  hinweis?: string | null;
}

export async function getJahresKatalog(jahr?: number): Promise<JahresKatalog> {
  const response = await apiClient.get<JahresKatalog>('/abwesenheiten', {
    params: jahr ? { jahr } : undefined,
  });
  return response.data;
}

export async function createAbwesenheitsart(
  data: AbwesenheitsartCreateData
): Promise<Abwesenheitsart> {
  const response = await apiClient.post<Abwesenheitsart>('/abwesenheiten', data);
  return response.data;
}

export async function updateAbwesenheitsart(
  code: string,
  data: AbwesenheitsartUpdateData
): Promise<Abwesenheitsart> {
  const response = await apiClient.patch<Abwesenheitsart>(
    `/abwesenheiten/katalog/${code}`,
    data
  );
  return response.data;
}

export async function getBetriebsferien(jahr?: number): Promise<Betriebsferien[]> {
  const response = await apiClient.get<Betriebsferien[]>('/abwesenheiten/betriebsferien', {
    params: jahr ? { jahr } : undefined,
  });
  return response.data;
}

export async function createBetriebsferien(data: {
  von_datum: string;
  bis_datum: string;
  bezeichnung?: string;
}): Promise<Betriebsferien> {
  const response = await apiClient.post<Betriebsferien>('/abwesenheiten/betriebsferien', data);
  return response.data;
}

export async function deleteBetriebsferien(id: string): Promise<void> {
  await apiClient.delete(`/abwesenheiten/betriebsferien/${id}`);
}
