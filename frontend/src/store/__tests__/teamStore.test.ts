import { describe, it, expect, vi, beforeEach } from 'vitest';

const getTeams = vi.fn();
const getActiveTeams = vi.fn();

vi.mock('../../services', () => ({
  getTeams: (...args: unknown[]) => getTeams(...args),
  getActiveTeams: (...args: unknown[]) => getActiveTeams(...args),
  createTeam: vi.fn(),
  updateTeam: vi.fn(),
  deleteTeam: vi.fn(),
  getErrorMessage: (e: unknown) => (e instanceof Error ? e.message : 'Fehler'),
  getErrorStatus: () => 0,
}));

import { useTeamStore } from '../teamStore';

const KOLONNE = {
  id: 'k1',
  name: 'Kolonne 1',
  is_active: true,
};

describe('teamStore', () => {
  beforeEach(() => {
    useTeamStore.getState().reset();
    getTeams.mockReset();
    getActiveTeams.mockReset();
    getTeams.mockResolvedValue([KOLONNE]);
    getActiveTeams.mockResolvedValue([KOLONNE]);
  });

  it('laedt die Kolonnen auch, wenn der Auto-Fetch vorher laeuft', async () => {
    // Regression: fetchTeams und fetchActiveTeams teilten sich einen
    // isLoading-Sperrflag. Der Auto-Fetch aus useTeam() laeuft zuerst und
    // setzt das Flag synchron; das unmittelbar danach aufgerufene
    // fetchTeams() wurde dadurch geschluckt - die Kolonnen-Liste blieb
    // immer leer. Der Ueberlappungsfall ist der relevante, nicht der
    // nacheinander aufgerufene.
    const store = useTeamStore.getState();

    const autoFetch = store.fetchActiveTeams();
    const listenFetch = store.fetchTeams(true);
    await Promise.all([autoFetch, listenFetch]);

    expect(getTeams).toHaveBeenCalled();
    expect(useTeamStore.getState().teams).toHaveLength(1);
    expect(useTeamStore.getState().activeTeams).toHaveLength(1);
  });

  it('laedt die Kolonnen auch, wenn fetchTeams zuerst laeuft', async () => {
    const store = useTeamStore.getState();

    await store.fetchTeams(true);
    await store.fetchActiveTeams();

    expect(useTeamStore.getState().teams).toHaveLength(1);
    expect(useTeamStore.getState().activeTeams).toHaveLength(1);
  });

  it('setzt isLoading wieder zurueck', async () => {
    const store = useTeamStore.getState();

    await store.fetchActiveTeams();
    await store.fetchTeams(true);

    expect(useTeamStore.getState().isLoading).toBe(false);
    expect(useTeamStore.getState().isLoadingTeams).toBe(false);
    expect(useTeamStore.getState().isLoadingActive).toBe(false);
  });

  it('meldet Fehler im Store', async () => {
    getTeams.mockRejectedValue(new Error('Serverfehler'));

    await useTeamStore.getState().fetchTeams(true);

    expect(useTeamStore.getState().error).toBe('Serverfehler');
    expect(useTeamStore.getState().isLoading).toBe(false);
  });
});
