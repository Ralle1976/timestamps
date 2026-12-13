/**
 * Cockpit-Store: Laden, Fehlerfall (letzter Stand bleibt sichtbar) und das
 * Polling im Minutentakt inklusive Abbruch.
 */
import { describe, expect, it, vi, beforeEach, afterEach } from 'vitest';
import type { CockpitKpi } from '../../types';

const getCockpitKpi = vi.fn();

vi.mock('../../services', () => ({
  getCockpitKpi: (...args: unknown[]) => getCockpitKpi(...args),
  getErrorMessage: (e: unknown) => (e instanceof Error ? e.message : 'Fehler'),
}));

import { COCKPIT_POLL_MS, useCockpitStore } from '../cockpitStore';

const KPI: CockpitKpi = {
  stand: '2026-12-09T12:00:00Z',
  mitarbeiter: { gesamt: 42, aktiv: 40, heute_im_dienst: 31, heute_offen: 3 },
  heute: { gekommen: 31, gegangen: 28, offene_schichten: 3 },
  antraege: { offen: 7, krank: 2 },
  korrekturen: { offen: 4, rueckfrage: 1 },
  monatsabschluss: { stufe: 'Freigabe', stufe_nummer: 3, abgeschlossen: 8, gesamt: 10 },
  audit: { integritaet_prozent: 100, eintraege: 512 },
  ueberstunden_stunden: 12.5,
  urlaub: { offene_antraege_tage: 5, resturlaub_tage: 18 },
  export: { gesperrt: false, letzter_lauf: null },
  hinweise: { offen: 5 },
  fehler: [],
};

describe('cockpitStore', () => {
  beforeEach(() => {
    getCockpitKpi.mockReset();
    useCockpitStore.setState({
      kpi: null,
      laedt: true,
      fehler: null,
      veraltet: false,
    });
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('uebernimmt den Stand aus der Antwort', async () => {
    getCockpitKpi.mockResolvedValue(KPI);

    await useCockpitStore.getState().laden();

    const state = useCockpitStore.getState();
    expect(state.kpi).toEqual(KPI);
    expect(state.fehler).toBeNull();
    expect(state.veraltet).toBe(false);
    expect(state.laedt).toBe(false);
  });

  it('behaelt den letzten Stand und markiert ihn nach einem Fehler als veraltet', async () => {
    getCockpitKpi.mockResolvedValueOnce(KPI);
    await useCockpitStore.getState().laden();

    getCockpitKpi.mockRejectedValueOnce(new Error('Server nicht erreichbar'));
    await useCockpitStore.getState().laden();

    const state = useCockpitStore.getState();
    expect(state.kpi).toEqual(KPI);
    expect(state.fehler).toBe('Server nicht erreichbar');
    expect(state.veraltet).toBe(true);
  });

  it('pollt im Minutentakt und beendet das Intervall beim Abbruch', async () => {
    vi.useFakeTimers();
    getCockpitKpi.mockResolvedValue(KPI);

    const stoppen = useCockpitStore.getState().pollingStarten();
    expect(getCockpitKpi).not.toHaveBeenCalled();

    await vi.advanceTimersByTimeAsync(COCKPIT_POLL_MS);
    expect(getCockpitKpi).toHaveBeenCalledTimes(1);

    await vi.advanceTimersByTimeAsync(COCKPIT_POLL_MS);
    expect(getCockpitKpi).toHaveBeenCalledTimes(2);

    stoppen();
    await vi.advanceTimersByTimeAsync(COCKPIT_POLL_MS);
    expect(getCockpitKpi).toHaveBeenCalledTimes(2);
  });

  it('pollt alle 60 Sekunden', () => {
    expect(COCKPIT_POLL_MS).toBe(60_000);
  });
});
