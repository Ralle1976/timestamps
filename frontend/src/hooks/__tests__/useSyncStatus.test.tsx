/**
 * useSyncStatus.syncNow: Nach einem Drain mit abgelehnten Ops (403/409/422)
 * muessen die Seiten-Daten neu geladen werden - der optimistische Offline-
 * Stempel-Status stimmt dann nicht mehr mit dem Server ueberein.
 * Der Hook haengt an React-Hooks und laeuft deshalb ueber eine Server-Render-
 * Sonde (effekte laufen dort nicht, syncNow bleibt aufrufbar).
 */
import { renderToStaticMarkup } from 'react-dom/server';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { DrainErgebnis } from '../../offline/syncEngine';

const { drainOutbox, fetchTodayEntries, setHistoryRange } = vi.hoisted(() => ({
  drainOutbox: vi.fn(),
  fetchTodayEntries: vi.fn(),
  setHistoryRange: vi.fn(),
}));

vi.mock('../../offline/syncEngine', () => ({ drainOutbox }));
vi.mock('../../offline/outbox', () => ({ zaehleKonflikte: () => Promise.resolve(0), zaehlePending: () => Promise.resolve(0) }));
vi.mock('../../store/timeEntryStore', () => ({
  useTimeEntryStore: Object.assign(vi.fn(), {
    getState: () => ({
      fetchTodayEntries,
      setHistoryRange,
      historyVon: '2026-12-01',
      historyBis: '2026-12-17',
    }),
  }),
}));

import { useSyncStatus } from '../useSyncStatus';

let hook: ReturnType<typeof useSyncStatus> | undefined;
function Sonde(): null {
  hook = useSyncStatus();
  return null;
}

function ergebnis(teil: Partial<DrainErgebnis>): DrainErgebnis {
  return { gesendet: 0, konflikte: 0, offen: 0, warnungen: [], ...teil };
}

describe('useSyncStatus.syncNow', () => {
  beforeEach(() => {
    vi.stubGlobal('navigator', { onLine: true });
    renderToStaticMarkup(<Sonde />);
    vi.clearAllMocks();
  });
  afterEach(() => vi.unstubAllGlobals());

  it('laedt die Seiten-Daten nach, wenn nur Ops abgelehnt wurden', async () => {
    drainOutbox.mockResolvedValue(ergebnis({ konflikte: 1 }));

    await hook!.syncNow();

    expect(fetchTodayEntries).toHaveBeenCalledTimes(1);
    expect(setHistoryRange).toHaveBeenCalledWith('2026-12-01', '2026-12-17');
  });

  it('laedt die Seiten-Daten nach gesendeten Ops wie bisher', async () => {
    drainOutbox.mockResolvedValue(ergebnis({ gesendet: 2 }));

    await hook!.syncNow();

    expect(fetchTodayEntries).toHaveBeenCalledTimes(1);
    expect(setHistoryRange).toHaveBeenCalledTimes(1);
  });

  it('laedt nichts nach, wenn weder gesendet noch abgelehnt wurde', async () => {
    drainOutbox.mockResolvedValue(ergebnis({ offen: 1 }));

    await hook!.syncNow();

    expect(fetchTodayEntries).not.toHaveBeenCalled();
    expect(setHistoryRange).not.toHaveBeenCalled();
  });
});
