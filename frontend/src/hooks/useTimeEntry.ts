/**
 * useTimeEntry Hook
 * Custom hook for time entry functionality (clock, today, history, edit/delete)
 */

import { useEffect } from 'react';
import { useTimeEntryStore } from '../store';
import type { ClockInRequest } from '../types';

export function useTimeEntry() {
  const {
    todayEntries,
    dashboardStats,
    currentStatus,
    historyEntries,
    historyVon,
    historyBis,
    hasMoreHistory,
    selectedTimezone,
    isClockingIn,
    isLoadingEntries,
    isLoadingHistory,
    isMutatingEntry,
    error,
    setSelectedTimezone,
    performClockIn,
    fetchTodayEntries,
    setHistoryRange,
    loadMoreHistory,
    updateEntryNotiz,
    removeEntry,
    clearError,
    reset,
  } = useTimeEntryStore();

  // Auto-fetch today + derived stats on mount
  useEffect(() => {
    fetchTodayEntries();
  }, [fetchTodayEntries]);

  // Antwort des Servers (z. B. clock_drift_warnung); undefined, wenn der
  // Stempel offline nur in der Outbox landet.
  const clockIn = (data: ClockInRequest) => performClockIn(data);

  const refresh = async () => {
    await fetchTodayEntries();
  };

  return {
    // Data
    todayEntries,
    dashboardStats,
    currentStatus,
    historyEntries,
    historyVon,
    historyBis,
    hasMoreHistory,
    selectedTimezone,

    // Status checks
    isCheckedIn: currentStatus === 'checked_in',
    isCheckedOut: currentStatus === 'checked_out',
    isOnBreak: currentStatus === 'on_break',

    // Loading states
    isClockingIn,
    isLoadingEntries,
    isLoadingHistory,
    isMutatingEntry,
    isLoading: isClockingIn || isLoadingEntries || isLoadingHistory,

    // Error
    error,

    // Actions
    setSelectedTimezone,
    clockIn,
    refresh,
    setHistoryRange,
    loadMoreHistory,
    updateEntryNotiz,
    removeEntry,
    clearError,
    reset,
  };
}
