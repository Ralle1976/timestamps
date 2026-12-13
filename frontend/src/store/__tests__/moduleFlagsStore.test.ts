/**
 * moduleFlagsStore (MS 13): fail-open, ein Request je Anmeldung, Zuruecksetzen beim Abmelden.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import type { BranchenEinstellungen, ModuleFlags } from '../../types';

const fetchBranchenEinstellungen = vi.fn();

vi.mock('../../services/branchenService', () => ({
  fetchBranchenEinstellungen: (...args: unknown[]) => fetchBranchenEinstellungen(...args),
}));

vi.mock('../authStore', async () => {
  const { create } = await import('zustand');
  return { useAuthStore: create<{ isAuthenticated: boolean }>(() => ({ isAuthenticated: true })) };
});

import { useAuthStore } from '../authStore';
import { useModuleFlagsStore } from '../moduleFlagsStore';
import { ALLE_MODULE_AKTIV } from '../../types';

const BUERO: ModuleFlags = { ...ALLE_MODULE_AKTIV, stempeluhr: false, kolonnen: false, schichtplan: false };

function einstellungen(flags: ModuleFlags): BranchenEinstellungen {
  return {
    preset: 'buero_agentur',
    preset_name: 'Büro / Agentur',
    flags,
    ueberschrieben: {},
    auswahl_offen: false,
    preset_gewaehlt_am: '2026-12-08T10:00:00Z',
  };
}

function zurueckgehalten<T>(wert: T): { promise: Promise<T>; loesen: () => void } {
  let loesen = () => undefined as void;
  const promise = new Promise<T>((erfuellen) => {
    loesen = () => erfuellen(wert);
  });
  return { promise, loesen };
}

describe('moduleFlagsStore', () => {
  beforeEach(() => {
    useModuleFlagsStore.getState().zuruecksetzen();
    fetchBranchenEinstellungen.mockReset();
    useAuthStore.setState({ isAuthenticated: true });
  });

  it('ist anfangs fail-open: jedes Modul sichtbar, Stand nicht geladen', () => {
    const state = useModuleFlagsStore.getState();

    expect(state.flags).toEqual(ALLE_MODULE_AKTIV);
    expect(state.geladen).toBe(false);
    expect(state.einstellungen).toBeNull();
  });

  it('uebernimmt einen gelieferten Mandantenstand', async () => {
    fetchBranchenEinstellungen.mockResolvedValue(einstellungen(BUERO));

    await useModuleFlagsStore.getState().laden();
    const state = useModuleFlagsStore.getState();

    expect(state.flags).toEqual(BUERO);
    expect(state.geladen).toBe(true);
    expect(state.einstellungen?.preset).toBe('buero_agentur');
  });

  it('fasst gleichzeitige Aufrufe zu einem Request zusammen', async () => {
    fetchBranchenEinstellungen.mockResolvedValue(einstellungen(BUERO));

    await Promise.all([useModuleFlagsStore.getState().laden(), useModuleFlagsStore.getState().laden()]);

    expect(fetchBranchenEinstellungen).toHaveBeenCalledTimes(1);
    expect(useModuleFlagsStore.getState().geladen).toBe(true);
  });

  it('bleibt fail-open, wenn das Laden scheitert', async () => {
    fetchBranchenEinstellungen.mockRejectedValue(new Error('Netzwerk'));

    await useModuleFlagsStore.getState().laden();
    const state = useModuleFlagsStore.getState();

    expect(state.geladen).toBe(true);
    expect(state.flags).toEqual(ALLE_MODULE_AKTIV);
  });

  it('bleibt fail-open, wenn die Antwort kein Flags-Objekt enthaelt', async () => {
    // Degenerierte 200-Antwort ({}): flags darf nicht undefined werden,
    // sonst crasht istAktiv() und die Navigation stirbt mit.
    fetchBranchenEinstellungen.mockResolvedValue({} as unknown as BranchenEinstellungen);

    await useModuleFlagsStore.getState().laden();
    const state = useModuleFlagsStore.getState();

    expect(state.geladen).toBe(true);
    expect(state.flags).toEqual(ALLE_MODULE_AKTIV);
  });

  it('setzt beim Abmelden zurueck, damit der naechste Nutzer neu laedt', () => {
    useModuleFlagsStore.getState().anwenden(einstellungen(BUERO));

    useAuthStore.setState({ isAuthenticated: false });
    const state = useModuleFlagsStore.getState();

    expect(state.flags).toEqual(ALLE_MODULE_AKTIV);
    expect(state.geladen).toBe(false);
    expect(state.einstellungen).toBeNull();
  });

  it('verwirft eine Antwort, die erst nach dem Abmelden eintrifft', async () => {
    const antwort = zurueckgehalten(einstellungen(BUERO));
    fetchBranchenEinstellungen.mockReturnValue(antwort.promise);

    const laden = useModuleFlagsStore.getState().laden();
    useAuthStore.setState({ isAuthenticated: false });
    antwort.loesen();
    await laden;
    const state = useModuleFlagsStore.getState();

    expect(state.flags).toEqual(ALLE_MODULE_AKTIV);
    expect(state.geladen).toBe(false);
  });
});
