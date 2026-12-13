/**
 * useTeam Hook
 * Custom hook for team/kolonne functionality (list + CRUD)
 */

import { useEffect } from 'react';
import { useTeamStore } from '../store';

export function useTeam() {
  const {
    teams,
    activeTeams,
    selectedTeamId,
    isLoading,
    isMutating,
    error,
    isNotImplemented,
    fetchTeams,
    fetchActiveTeams,
    create,
    update,
    deactivate,
    selectTeam,
    clearError,
    reset,
  } = useTeamStore();

  // Auto-fetch active teams on mount
  useEffect(() => {
    fetchActiveTeams();
  }, [fetchActiveTeams]);

  const selectedTeam = teams.find((team) => team.id === selectedTeamId) || null;

  return {
    // Data
    teams,
    activeTeams,
    selectedTeamId,
    selectedTeam,

    // Loading states
    isLoading,
    isMutating,

    // Error / honest 501 state
    error,
    isNotImplemented,

    // Actions
    fetchTeams,
    fetchActiveTeams,
    create,
    update,
    deactivate,
    selectTeam,
    clearError,
    reset,
  };
}
