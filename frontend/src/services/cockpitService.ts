/**
 * Cockpit-Service
 * Contract: GET /cockpit/kpi (nur Backoffice-Rollen, mandantenweit).
 */

import { apiClient } from './api';
import type { CockpitKpi } from '../types';

export async function getCockpitKpi(): Promise<CockpitKpi> {
  const response = await apiClient.get<CockpitKpi>('/cockpit/kpi');
  return response.data;
}
