/**
 * Antrag Store
 * Zustand store für eigene Anträge (Urlaub) und Krankmeldungen (Anzeige,
 * §5 EFZG — Status 'angezeigt', kein Genehmigungs-Workflow).
 */

import { create } from 'zustand';
import {
  createAntrag,
  getAntraege,
  approveAntrag,
  withdrawAntrag,
  storniereAntrag,
  proposeAntragGegenvorschlag,
  acceptAntragGegenvorschlag,
  rejectAntragGegenvorschlag,
  getErrorMessage,
} from '../services';
import type {
  AntragResponse,
  CreateAntragRequest,
  AntragGegenvorschlagRequest,
  ApplicationStatus,
} from '../types';

interface AntragState {
  // Data
  antraege: AntragResponse[];
  statusFilter: ApplicationStatus | null;

  // Loading states
  isLoading: boolean;
  isSubmitting: boolean;
  isProcessing: boolean;

  // Error states
  error: string | null;

  // Actions
  fetchAntraege: (statusFilter?: ApplicationStatus | null) => Promise<void>;
  submitAntrag: (data: CreateAntragRequest) => Promise<void>;
  approve: (id: string) => Promise<AntragResponse>;
  reject: (id: string, ablehnungsgrund: string) => Promise<AntragResponse>;
  proposeCounter: (id: string, data: AntragGegenvorschlagRequest) => Promise<AntragResponse>;
  acceptCounter: (id: string) => Promise<AntragResponse>;
  rejectCounter: (id: string, grund: string) => Promise<AntragResponse>;
  withdraw: (id: string) => Promise<void>;
  stornieren: (id: string, grund: string) => Promise<AntragResponse>;
  clearError: () => void;
  reset: () => void;
}

let fetchSeq = 0;
let fetchController: AbortController | null = null;

function isAbortError(error: unknown): boolean {
  if (typeof error !== 'object' || error === null) return false;
  const err = error as { name?: string; code?: string };
  return (
    err.name === 'CanceledError' ||
    err.name === 'AbortError' ||
    err.code === 'ERR_CANCELED'
  );
}

export const useAntragStore = create<AntragState>((set, get) => ({
  antraege: [],
  statusFilter: null,

  isLoading: false,
  isSubmitting: false,
  isProcessing: false,

  error: null,

  fetchAntraege: async (statusFilter = null) => {
    fetchController?.abort();
    const controller = new AbortController();
    fetchController = controller;
    const seq = ++fetchSeq;
    set({ isLoading: true, error: null, statusFilter });
    try {
      const antraege = await getAntraege(statusFilter ?? undefined, controller.signal);
      if (seq !== fetchSeq || controller.signal.aborted) return;
      set({ antraege, isLoading: false });
    } catch (error) {
      if (seq !== fetchSeq || controller.signal.aborted || isAbortError(error)) return;
      set({ isLoading: false, error: getErrorMessage(error) });
    } finally {
      if (fetchController === controller) {
        fetchController = null;
      }
    }
  },

  submitAntrag: async (data: CreateAntragRequest) => {
    set({ isSubmitting: true, error: null });
    try {
      await createAntrag(data);
      await get().fetchAntraege(get().statusFilter);
      set({ isSubmitting: false });
    } catch (error) {
      set({ isSubmitting: false, error: getErrorMessage(error) });
      throw error;
    }
  },

  approve: async (id: string) => {
    set({ isProcessing: true, error: null });
    try {
      const updated = await approveAntrag(id, { status: 'genehmigt' });
      await get().fetchAntraege(get().statusFilter);
      set({ isProcessing: false });
      return updated;
    } catch (error) {
      set({ isProcessing: false, error: getErrorMessage(error) });
      throw error;
    }
  },

  reject: async (id: string, ablehnungsgrund: string) => {
    set({ isProcessing: true, error: null });
    try {
      const updated = await approveAntrag(id, {
        status: 'abgelehnt',
        ablehnungsgrund,
      });
      await get().fetchAntraege(get().statusFilter);
      set({ isProcessing: false });
      return updated;
    } catch (error) {
      set({ isProcessing: false, error: getErrorMessage(error) });
      throw error;
    }
  },

  withdraw: async (id: string) => {
    set({ isProcessing: true, error: null });
    try {
      await withdrawAntrag(id);
      await get().fetchAntraege(get().statusFilter);
      set({ isProcessing: false });
    } catch (error) {
      set({ isProcessing: false, error: getErrorMessage(error) });
      throw error;
    }
  },

  stornieren: async (id: string, grund: string) => {
    set({ isProcessing: true, error: null });
    try {
      const updated = await storniereAntrag(id, grund);
      await get().fetchAntraege(get().statusFilter);
      set({ isProcessing: false });
      return updated;
    } catch (error) {
      set({ isProcessing: false, error: getErrorMessage(error) });
      throw error;
    }
  },

  proposeCounter: async (id: string, data: AntragGegenvorschlagRequest) => {
    set({ isProcessing: true, error: null });
    try {
      const updated = await proposeAntragGegenvorschlag(id, data);
      await get().fetchAntraege(get().statusFilter);
      set({ isProcessing: false });
      return updated;
    } catch (error) {
      set({ isProcessing: false, error: getErrorMessage(error) });
      throw error;
    }
  },

  acceptCounter: async (id: string) => {
    set({ isProcessing: true, error: null });
    try {
      const updated = await acceptAntragGegenvorschlag(id);
      await get().fetchAntraege(get().statusFilter);
      set({ isProcessing: false });
      return updated;
    } catch (error) {
      set({ isProcessing: false, error: getErrorMessage(error) });
      throw error;
    }
  },

  rejectCounter: async (id: string, grund: string) => {
    set({ isProcessing: true, error: null });
    try {
      const updated = await rejectAntragGegenvorschlag(id, grund);
      await get().fetchAntraege(get().statusFilter);
      set({ isProcessing: false });
      return updated;
    } catch (error) {
      set({ isProcessing: false, error: getErrorMessage(error) });
      throw error;
    }
  },

  clearError: () => {
    set({ error: null });
  },

  reset: () => {
    fetchSeq += 1;
    fetchController?.abort();
    fetchController = null;
    set({
      antraege: [],
      statusFilter: null,
      isLoading: false,
      isSubmitting: false,
      isProcessing: false,
      error: null,
    });
  },
}));
