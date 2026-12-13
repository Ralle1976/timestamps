/**
 * Team/Kolonne Service
 * API calls for team management — Pfade gemäß routers/kolonnen.py.
 */

import apiClient from './api';
import type {
  KolonneListResponse,
  KolonneResponse,
  KolonneMember,
  CreateKolonneRequest,
} from '../types';

/**
 * Get all kolonnen (optional is_active filter)
 */
export async function getTeams(params?: { is_active?: boolean }): Promise<KolonneListResponse> {
  const response = await apiClient.get<KolonneListResponse>('/kolonnen', { params });
  return response.data;
}

/**
 * Get active teams only
 */
export async function getActiveTeams(): Promise<KolonneListResponse> {
  return getTeams({ is_active: true });
}

/**
 * Get a specific kolonne by ID
 */
export async function getTeam(id: string): Promise<KolonneResponse> {
  const response = await apiClient.get<KolonneResponse>(`/kolonnen/${id}`);
  return response.data;
}

/**
 * Create a new kolonne
 */
export async function createTeam(data: CreateKolonneRequest): Promise<KolonneResponse> {
  const response = await apiClient.post<KolonneResponse>('/kolonnen', data);
  return response.data;
}

/**
 * Update a kolonne
 */
export async function updateTeam(
  id: string,
  data: Partial<CreateKolonneRequest>
): Promise<KolonneResponse> {
  const response = await apiClient.patch<KolonneResponse>(`/kolonnen/${id}`, data);
  return response.data;
}

/**
 * Deactivate a kolonne (soft delete)
 */
export async function deleteTeam(id: string): Promise<void> {
  await apiClient.delete(`/kolonnen/${id}`);
}

/**
 * List members of a kolonne (Backend: List[dict])
 */
export async function getTeamMembers(id: string): Promise<KolonneMember[]> {
  const response = await apiClient.get<KolonneMember[]>(`/kolonnen/${id}/members`);
  return response.data;
}

/**
 * Assign a user (mitarbeiter id) to a team
 */
export async function assignUserToTeam(
  userId: string,
  teamId: string,
  options?: { rolle?: 'mitglied' | 'fuehrer'; ist_haupt?: boolean }
): Promise<void> {
  await apiClient.post(`/kolonnen/${teamId}/members`, {
    user_id: userId,
    ...(options?.rolle ? { rolle: options.rolle } : {}),
    ...(options?.ist_haupt !== undefined ? { ist_haupt: options.ist_haupt } : {}),
  });
}

/**
 * Remove a user from a team
 */
export async function removeUserFromTeam(userId: string, teamId: string): Promise<void> {
  await apiClient.delete(`/kolonnen/${teamId}/members/${userId}`);
}
