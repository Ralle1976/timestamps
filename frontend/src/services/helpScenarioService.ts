/**
 * Help Scenarios & Interactive Wizard Service (Pillar 4)
 * Lädt DB-gestützte Szenarien & Schritt-für-Schritt-Assistenten von
 * `/api/v1/help/scenarios` mit graceful Offline-/Fallback-Katalog.
 */

import { apiClient } from './api';
import { BASE_HELP_SCENARIOS_FALLBACK } from './helpScenarioFallbackBase';
import { EXTRA_HELP_SCENARIOS_FALLBACK } from './helpScenarioFallbackExtra';

export type HelpActionType = 'observe' | 'click' | 'fill' | 'navigate';
export type HelpArrowPlacement = 'auto' | 'top' | 'bottom' | 'left' | 'right' | 'none';

export interface HelpWizardStep {
  id: string;
  scenario_id: string;
  step_order: number;
  title: string;
  body: string;
  route: string;
  target_selectors: string[];
  action_type: HelpActionType;
  action_payload?: Record<string, unknown> | null;
  arrow_placement: HelpArrowPlacement;
  mobile_hint?: string | null;
}

export interface HelpScenarioSummary {
  id: string;
  slug: string;
  tenant_id: string | null;
  title: string;
  category: string;
  role_scope: string[];
  module_flag: string | null;
  description: string;
  estimated_sec: number;
  sort_order: number;
  is_active: boolean;
  version: number;
  step_count?: number;
  created_at?: string;
  updated_at?: string;
}

export interface HelpScenarioDetail extends HelpScenarioSummary {
  steps: HelpWizardStep[];
}

export interface HelpScenarioFilterParams {
  module_flag?: string;
  category?: string;
  role?: string;
  include_inactive?: boolean;
}

/**
 * Offline-Fallback spiegelt die 12 eingebauten DB-Szenarien, falls die API
 * vorübergehend nicht erreichbar ist (z. B. Offline-PWA-Modus oder isolierte Tests).
 */
export const BUILTIN_HELP_SCENARIOS_FALLBACK: HelpScenarioDetail[] = [
  ...BASE_HELP_SCENARIOS_FALLBACK,
  ...EXTRA_HELP_SCENARIOS_FALLBACK,
];

function filterFallbackScenarios(params?: HelpScenarioFilterParams): HelpScenarioSummary[] {
  return BUILTIN_HELP_SCENARIOS_FALLBACK.filter((sc) => {
    if (!params?.include_inactive && !sc.is_active) return false;
    if (params?.category && sc.category !== params.category) return false;
    if (params?.module_flag && sc.module_flag !== params.module_flag) return false;
    if (params?.role && sc.role_scope.length > 0 && !sc.role_scope.includes(params.role)) {
      return false;
    }
    return true;
  });
}

export async function fetchHelpScenarios(
  params?: HelpScenarioFilterParams
): Promise<{ scenarios: HelpScenarioSummary[]; fromFallback: boolean }> {
  try {
    const { data } = await apiClient.get<HelpScenarioSummary[]>('/help/scenarios', {
      params,
    });
    if (Array.isArray(data) && data.length > 0) {
      return { scenarios: data, fromFallback: false };
    }
    if (Array.isArray(data) && params && (params.category || params.module_flag || params.role)) {
      return { scenarios: data, fromFallback: false };
    }
    return { scenarios: filterFallbackScenarios(params), fromFallback: true };
  } catch {
    return { scenarios: filterFallbackScenarios(params), fromFallback: true };
  }
}

export async function fetchHelpScenario(
  idOrSlug: string
): Promise<{ scenario: HelpScenarioDetail | null; fromFallback: boolean }> {
  const key = idOrSlug.trim();
  if (!key) return { scenario: null, fromFallback: true };
  try {
    const { data } = await apiClient.get<HelpScenarioDetail>(
      `/help/scenarios/${encodeURIComponent(key)}`
    );
    return { scenario: data, fromFallback: false };
  } catch {
    const fallback =
      BUILTIN_HELP_SCENARIOS_FALLBACK.find(
        (s) => s.id === key || s.slug === key.toLowerCase()
      ) ?? null;
    return { scenario: fallback, fromFallback: true };
  }
}
