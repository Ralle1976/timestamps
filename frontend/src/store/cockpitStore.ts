/**
 * Cockpit-Store (MS 11) — Live-Kennzahlen der Verwaltung.
 *
 * Zustand statt Page-State: der letzte gueltige Stand bleibt erhalten, wenn
 * die Seite verlassen wird. Schlaegt ein Abruf fehl, bleibt der Stand
 * sichtbar und wird als veraltet markiert — es werden keine Zahlen erfunden.
 */

import { create } from 'zustand';
import { getCockpitKpi, getErrorMessage } from '../services';
import type { CockpitKpi } from '../types';

/** Abstand zwischen zwei Aktualisierungen des Cockpit-Standes. */
export const COCKPIT_POLL_MS = 60_000;

interface CockpitState {
  kpi: CockpitKpi | null;
  /** true, solange der erste Abruf laeuft. */
  laedt: boolean;
  /** Fehlermeldung des letzten Abrufs (null = alles ok). */
  fehler: string | null;
  /** true, wenn der angezeigte Stand aelter als der letzte Abruf ist. */
  veraltet: boolean;
  laden: () => Promise<void>;
  /** Startet das Polling; zurueck kommt die Abbruchfunktion. */
  pollingStarten: () => () => void;
}

export const useCockpitStore = create<CockpitState>((set, get) => ({
  kpi: null,
  laedt: true,
  fehler: null,
  veraltet: false,

  laden: async () => {
    try {
      const kpi = await getCockpitKpi();
      set({ kpi, fehler: null, veraltet: false, laedt: false });
    } catch (error) {
      set({ fehler: getErrorMessage(error), veraltet: true, laedt: false });
    }
  },

  pollingStarten: () => {
    const timer = setInterval(() => {
      void get().laden();
    }, COCKPIT_POLL_MS);
    return () => clearInterval(timer);
  },
}));
