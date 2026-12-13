/**
 * Team Store
 * Zustand store für Kolonnen: Liste + CRUD (Backend-Endpoints sind
 * teilweise noch 501 — wird als solcher markiert, nicht verschleiert).
 */

import { create } from 'zustand';
import {
  getActiveTeams,
  getTeams,
  createTeam,
  updateTeam,
  deleteTeam,
  getErrorMessage,
  getErrorStatus,
} from '../services';
import type { KolonneResponse, CreateKolonneRequest } from '../types';

interface TeamState {
  // Data
  teams: KolonneResponse[];
  activeTeams: KolonneResponse[];
  selectedTeamId: string | null;

  // Loading states
  /** true, solange irgendein Listen-Request laeuft (Anzeige) */
  isLoading: boolean;
  /** eigener Schutz gegen Doppel-Request fuer fetchTeams */
  isLoadingTeams: boolean;
  /** eigener Schutz gegen Doppel-Request fuer fetchActiveTeams */
  isLoadingActive: boolean;
  isMutating: boolean;

  // Error states
  error: string | null;
  // Echter 501-Zustand des Backends ("noch nicht angebunden") — Info, kein Bug
  isNotImplemented: boolean;

  // Actions
  fetchTeams: (isActive?: boolean) => Promise<void>;
  fetchActiveTeams: () => Promise<void>;
  create: (data: CreateKolonneRequest) => Promise<void>;
  update: (id: string, data: Partial<CreateKolonneRequest>) => Promise<void>;
  deactivate: (id: string) => Promise<void>;
  selectTeam: (teamId: string | null) => void;
  clearError: () => void;
  reset: () => void;
}

function describeError(error: unknown): { message: string; notImplemented: boolean } {
  return {
    message: getErrorMessage(error),
    notImplemented: getErrorStatus(error) === 501,
  };
}

export const useTeamStore = create<TeamState>((set, get) => ({
  teams: [],
  activeTeams: [],
  selectedTeamId: null,

  isLoading: false,
  isLoadingTeams: false,
  isLoadingActive: false,
  isMutating: false,

  error: null,
  isNotImplemented: false,

  // Backend-Contract: is_active ist ein harter Filter (bool, Default true) —
  // es gibt kein "alle", nur aktiv ODER inaktiv.
  //
  // Wichtig: fetchTeams und fetchActiveTeams teilen sich KEINEN Sperrflag.
  // Mit einem gemeinsamen Flag hat der Auto-Fetch aus useTeam() den Aufruf
  // von fetchTeams() geschluckt - die Kolonnen-Liste blieb immer leer.
  fetchTeams: async (isActive = true) => {
    if (get().isLoadingTeams) return;
    set({ isLoadingTeams: true, isLoading: true, error: null, isNotImplemented: false });
    try {
      const teams = await getTeams({ is_active: isActive });
      set({
        teams,
        activeTeams: teams.filter((team) => team.is_active),
        isLoadingTeams: false,
        isLoading: get().isLoadingActive,
      });
    } catch (error) {
      const described = describeError(error);
      set({
        isLoadingTeams: false,
        isLoading: get().isLoadingActive,
        error: described.message,
        isNotImplemented: described.notImplemented,
      });
    }
  },

  fetchActiveTeams: async () => {
    if (get().isLoadingActive) return;
    set({ isLoadingActive: true, isLoading: true, error: null, isNotImplemented: false });
    try {
      const teams = await getActiveTeams();
      set({ activeTeams: teams, isLoadingActive: false, isLoading: get().isLoadingTeams });
    } catch (error) {
      const described = describeError(error);
      set({
        isLoadingActive: false,
        isLoading: get().isLoadingTeams,
        error: described.message,
        isNotImplemented: described.notImplemented,
      });
    }
  },

  create: async (data: CreateKolonneRequest) => {
    set({ isMutating: true, error: null, isNotImplemented: false });
    try {
      await createTeam(data);
      await get().fetchTeams();
      set({ isMutating: false });
    } catch (error) {
      const described = describeError(error);
      set({
        isMutating: false,
        error: described.message,
        isNotImplemented: described.notImplemented,
      });
      throw error;
    }
  },

  update: async (id: string, data: Partial<CreateKolonneRequest>) => {
    set({ isMutating: true, error: null, isNotImplemented: false });
    try {
      await updateTeam(id, data);
      await get().fetchTeams();
      set({ isMutating: false });
    } catch (error) {
      const described = describeError(error);
      set({
        isMutating: false,
        error: described.message,
        isNotImplemented: described.notImplemented,
      });
      throw error;
    }
  },

  deactivate: async (id: string) => {
    set({ isMutating: true, error: null, isNotImplemented: false });
    try {
      await deleteTeam(id);
      await get().fetchTeams();
      set({ isMutating: false });
    } catch (error) {
      const described = describeError(error);
      set({
        isMutating: false,
        error: described.message,
        isNotImplemented: described.notImplemented,
      });
      throw error;
    }
  },

  selectTeam: (teamId: string | null) => {
    set({ selectedTeamId: teamId });
  },

  clearError: () => {
    set({ error: null, isNotImplemented: false });
  },

  reset: () => {
    set({
      teams: [],
      activeTeams: [],
      selectedTeamId: null,
      isLoading: false,
      isLoadingTeams: false,
      isLoadingActive: false,
      isMutating: false,
      error: null,
      isNotImplemented: false,
    });
  },
}));
