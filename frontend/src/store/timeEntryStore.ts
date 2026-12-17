/**
 * Time Entry Store
 * Zustand store für Stempeln, History (Range + Load-more) und die aus
 * der History abgeleiteten Statistiken (kein /stats-Endpoint im Backend).
 */

import { create } from 'zustand';
import {
  clockIn,
  getTodayEntries,
  getTimeEntries,
  updateTimeEntry,
  deleteTimeEntry,
  getErrorMessage,
} from '../services';
import { enqueueOp } from '../offline/outbox';
import { toDateString, computeDashboardStats, statistik_fenster } from '../utils';
import type { ClockStatus } from '../utils';
import type { ZeitEntry, DashboardStats, ClockInRequest, ClockInResponse, HistoryParams, TimeEntryType } from '../types';

const HISTORY_PAGE_SIZE = 50;

/**
 * Offline (MS 6 Baustellen-PWA): Aktion landet in der IndexedDB-Outbox
 * statt als Fehlerbanner; der Drain holt sie nach, sobald wieder Netz
 * da ist (useSyncStatus). Strikter Check, weil node-Tests onLine als
 * undefined liefern.
 */
function istOffline(): boolean {
  return navigator.onLine !== true;
}

function istNetzwerkFehler(err: unknown): boolean {
  if (istOffline()) return true;
  if (typeof err === 'object' && err !== null) {
    const e = err as { response?: unknown; code?: string; message?: string };
    if (!e.response && (e.code === 'ERR_NETWORK' || e.message === 'Network Error')) {
      return true;
    }
  }
  return false;
}

function resolveDefaultTimezone(): string {
  try {
    if (typeof window !== 'undefined') {
      const stored = window.localStorage.getItem('timestamps_event_timezone');
      if (stored && stored.trim()) return stored.trim();
    }
    return Intl.DateTimeFormat().resolvedOptions().timeZone || 'Europe/Berlin';
  } catch {
    return 'Europe/Berlin';
  }
}

function enrichClockPayload(data: ClockInRequest, selectedTimezone?: string): ClockInRequest {
  const nowIso = new Date().toISOString();
  const tz = selectedTimezone || resolveDefaultTimezone();
  return {
    ...data,
    occurred_at_utc: data.occurred_at_utc ?? nowIso,
    client_sent_at_utc: nowIso,
    event_timezone: data.event_timezone ?? tz,
  };
}

/** Stempel-Typ auf den resultierenden Clock-Status mappen (online wie offline). */
function statusAusTyp(typ: TimeEntryType): ClockStatus {
  if (typ === 'gehen') return 'checked_out';
  if (typ === 'pause_start') return 'on_break';
  return 'checked_in';
}

interface TimeEntryState {
  // Dashboard-Daten (heute + abgeleitete Statistiken aus dem Monatsfenster)
  todayEntries: ZeitEntry[];
  dashboardStats: DashboardStats | null;
  currentStatus: ClockStatus;

  // History (Zeiterfassungs-Seite)
  historyEntries: ZeitEntry[];
  historyVon: string;
  historyBis: string;
  hasMoreHistory: boolean;
  selectedTimezone: string;

  // Loading states
  isClockingIn: boolean;
  isLoadingEntries: boolean;
  isLoadingHistory: boolean;
  isMutatingEntry: boolean;

  // Error states
  error: string | null;

  // Actions
  setSelectedTimezone: (tz: string) => void;
  performClockIn: (data: ClockInRequest) => Promise<ClockInResponse | undefined>;
  fetchTodayEntries: () => Promise<void>;
  setHistoryRange: (von: string, bis: string) => Promise<void>;
  loadMoreHistory: () => Promise<void>;
  updateEntryNotiz: (id: string, notiz: string) => Promise<void>;
  removeEntry: (id: string, grund: string) => Promise<void>;
  clearError: () => void;
  reset: () => void;
}

/** GET /zeiterfassung/history mit Pagination-Parametern */
async function fetchHistoryPage(params: HistoryParams): Promise<ZeitEntry[]> {
  return getTimeEntries({
    ...params,
    limit: HISTORY_PAGE_SIZE,
  });
}

function replaceEntry(entries: ZeitEntry[], updated: Partial<ZeitEntry>): ZeitEntry[] {
  return entries.map((entry) => (entry.id === updated.id ? { ...entry, ...updated } : entry));
}

export const useTimeEntryStore = create<TimeEntryState>((set, get) => ({
  // Initial state
  todayEntries: [],
  dashboardStats: null,
  currentStatus: 'checked_out',

  historyEntries: [],
  historyVon: toDateString(new Date()),
  historyBis: toDateString(new Date()),
  hasMoreHistory: false,
  selectedTimezone: resolveDefaultTimezone(),

  isClockingIn: false,
  isLoadingEntries: false,
  isLoadingHistory: false,
  isMutatingEntry: false,

  error: null,

  // Actions
  setSelectedTimezone: (tz: string) => {
    try {
      if (typeof window !== 'undefined') {
        window.localStorage.setItem('timestamps_event_timezone', tz);
      }
    } catch {
      // ignore storage errors
    }
    set({ selectedTimezone: tz });
  },

  performClockIn: async (data: ClockInRequest) => {
    const payload = enrichClockPayload(data, get().selectedTimezone);
    set({ isClockingIn: true, error: null });
    if (istOffline()) {
      await enqueueOp('clockin', payload as unknown as Record<string, unknown>);
      set({ isClockingIn: false, currentStatus: statusAusTyp(data.typ) });
      return;
    }
    try {
      const response = await clockIn(payload);
      set({ currentStatus: statusAusTyp(data.typ) });
      await get().fetchTodayEntries();
      set({ isClockingIn: false });
      return response;
    } catch (error) {
      if (istNetzwerkFehler(error)) {
        // Optimistischen Status behalten und in die Outbox; kein Fehlerbanner.
        await enqueueOp('clockin', payload as unknown as Record<string, unknown>);
        set({ isClockingIn: false, currentStatus: statusAusTyp(data.typ) });
        return;
      }
      set({ isClockingIn: false, error: getErrorMessage(error) });
      throw error;
    }
  },

  fetchTodayEntries: async () => {
    if (get().isLoadingEntries) return;
    if (istOffline()) return; // Offline: kein Fehlerbanner, Outbox holt nach.
    set({ isLoadingEntries: true, error: null });
    try {
      // Ein Fenster-Monitor: Tagesliste + History fuer die Statistiken.
      // Der Ladebereich beginnt am frueheren von Monats- und Wochenanfang -
      // am Monatsanfang beginnt die Woche vorher, sonst fehlen ihre Tage
      // in der Wochenstatistik.
      const fenster = statistik_fenster();

      const [todayList, history] = await Promise.all([
        getTodayEntries(),
        getTimeEntries({ von_datum: fenster.von, limit: 1000 }),
      ]);

      const stats = computeDashboardStats(history);
      set({
        todayEntries: todayList,
        dashboardStats: stats,
        currentStatus: stats.current_status,
        isLoadingEntries: false,
      });
    } catch (error) {
      set({ isLoadingEntries: false, error: getErrorMessage(error) });
    }
  },

  setHistoryRange: async (von: string, bis: string) => {
    set({ isLoadingHistory: true, error: null, historyVon: von, historyBis: bis });
    try {
      const entries = await fetchHistoryPage({ von_datum: von, bis_datum: bis });
      set({
        historyEntries: entries,
        hasMoreHistory: entries.length >= HISTORY_PAGE_SIZE,
        isLoadingHistory: false,
      });
    } catch (error) {
      // Offline: History-Stand halten, kein Fehlerbanner (Outbox-Badge reicht).
      if (istOffline()) {
        set({ isLoadingHistory: false });
        return;
      }
      set({ isLoadingHistory: false, error: getErrorMessage(error) });
    }
  },

  loadMoreHistory: async () => {
    const { historyVon, historyBis, historyEntries, isLoadingHistory } = get();
    if (isLoadingHistory || !get().hasMoreHistory) return;
    set({ isLoadingHistory: true, error: null });
    try {
      const entries = await fetchHistoryPage({
        von_datum: historyVon,
        bis_datum: historyBis,
        offset: historyEntries.length,
      });
      set({
        historyEntries: [...historyEntries, ...entries],
        hasMoreHistory: entries.length >= HISTORY_PAGE_SIZE,
        isLoadingHistory: false,
      });
    } catch (error) {
      // Offline: nichts Nachladbares, kein Fehlerbanner.
      if (istOffline()) {
        set({ isLoadingHistory: false });
        return;
      }
      set({ isLoadingHistory: false, error: getErrorMessage(error) });
    }
  },

  updateEntryNotiz: async (id: string, notiz: string) => {
    set({ isMutatingEntry: true, error: null });
    try {
      const updated = await updateTimeEntry(id, notiz);
      set((state) => ({
        todayEntries: replaceEntry(state.todayEntries, updated),
        historyEntries: replaceEntry(state.historyEntries, updated),
        isMutatingEntry: false,
      }));
    } catch (error) {
      if (istOffline()) {
        // Lokal anwenden; Konflikte zeigt der Sync-Status beim Drain.
        set((state) => ({
          todayEntries: replaceEntry(state.todayEntries, { id, notiz }),
          historyEntries: replaceEntry(state.historyEntries, { id, notiz }),
          isMutatingEntry: false,
        }));
        await enqueueOp('update_notiz', { id, notiz });
        return;
      }
      set({ isMutatingEntry: false, error: getErrorMessage(error) });
      throw error;
    }
  },
  removeEntry: async (id: string, grund: string) => {
    set({ isMutatingEntry: true, error: null });
    try {
      await deleteTimeEntry(id, grund);
      set((state) => ({
        todayEntries: state.todayEntries.filter((entry) => entry.id !== id),
        historyEntries: state.historyEntries.filter((entry) => entry.id !== id),
        isMutatingEntry: false,
      }));
      await get().fetchTodayEntries();
    } catch (error) {
      if (istOffline()) {
        set((state) => ({
          todayEntries: state.todayEntries.filter((entry) => entry.id !== id),
          historyEntries: state.historyEntries.filter((entry) => entry.id !== id),
          isMutatingEntry: false,
        }));
        await enqueueOp('delete', { id, grund });
        return;
      }
      set({ isMutatingEntry: false, error: getErrorMessage(error) });
      throw error;
    }
  },

  clearError: () => {
    set({ error: null });
  },

  reset: () => {
    set({
      todayEntries: [],
      dashboardStats: null,
      currentStatus: 'checked_out',
      historyEntries: [],
      historyVon: toDateString(new Date()),
      historyBis: toDateString(new Date()),
      hasMoreHistory: false,
      isClockingIn: false,
      isLoadingEntries: false,
      isLoadingHistory: false,
      isMutatingEntry: false,
      error: null,
    });
  },
}));
