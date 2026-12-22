/**
 * useAntrag Hook
 * Custom hook für Anträge (Urlaub) und Krankmeldungen (Anzeige, §5 EFZG)
 */

import { useEffect } from 'react';
import { useAntragStore } from '../store';
import type { ApplicationStatus, CreateAntragRequest } from '../types';

export function useAntrag() {
  const {
    antraege,
    statusFilter,
    isLoading,
    isSubmitting,
    isProcessing,
    error,
    fetchAntraege,
    submitAntrag,
    approve,
    reject,
    proposeCounter,
    acceptCounter,
    rejectCounter,
    withdraw,
    stornieren,
    clearError,
    reset,
  } = useAntragStore();

  // Auto-fetch on mount
  useEffect(() => {
    fetchAntraege();
  }, [fetchAntraege]);

  const create = async (data: CreateAntragRequest) => {
    await submitAntrag(data);
  };

  const filterByStatus = async (status: ApplicationStatus | null) => {
    await fetchAntraege(status);
  };

  return {
    // Data
    antraege,
    statusFilter,

    // Loading states
    isLoading,
    isSubmitting,
    isProcessing,

    // Error
    error,

    // Actions
    create,
    filterByStatus,
    fetchAntraege,
    approve,
    reject,
    proposeCounter,
    acceptCounter,
    rejectCounter,
    withdraw,
    stornieren,
    clearError,
    reset,
  };
}
