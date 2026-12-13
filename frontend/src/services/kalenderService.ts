/**
 * Kalender-Service
 * Contract: GET /kalender/matrix (Admin) und GET /kalender/mitarbeiter.
 */

import apiClient from './api';
import type { TeamMatrix } from '../types';

export interface MitarbeiterOption {
  id: string;
  name: string;
  kolonne_id?: string | null;
}

export async function getTeamMatrix(
  vonDatum: string,
  bisDatum: string,
  kolonneId?: string
): Promise<TeamMatrix> {
  const response = await apiClient.get<TeamMatrix>('/kalender/matrix', {
    params: { von_datum: vonDatum, bis_datum: bisDatum, kolonne_id: kolonneId },
  });
  return response.data;
}

export async function getMitarbeiterOptionen(): Promise<MitarbeiterOption[]> {
  const response = await apiClient.get<MitarbeiterOption[]>('/kalender/mitarbeiter');
  return response.data;
}
