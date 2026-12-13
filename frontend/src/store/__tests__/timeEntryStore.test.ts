import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';

const getTodayEntries = vi.fn();
const getTimeEntries = vi.fn();

vi.mock('../../services', () => ({
  clockIn: vi.fn(),
  getTodayEntries: (...args: unknown[]) => getTodayEntries(...args),
  getTimeEntries: (...args: unknown[]) => getTimeEntries(...args),
  updateTimeEntry: vi.fn(),
  deleteTimeEntry: vi.fn(),
  getErrorMessage: (e: unknown) => (e instanceof Error ? e.message : 'Fehler'),
}));

import { useTimeEntryStore } from '../timeEntryStore';

describe('timeEntryStore', () => {
  beforeEach(() => {
    // node-Environment: navigator.onLine ist undefined, nicht false -
    // ohne true nimmt der Store istOffline() an und faehrt nicht fetchen.
    (navigator as { onLine: boolean }).onLine = true;
    useTimeEntryStore.getState().reset();
    getTodayEntries.mockReset();
    getTimeEntries.mockReset();
    getTodayEntries.mockResolvedValue([]);
    getTimeEntries.mockResolvedValue([]);
    vi.useFakeTimers();
    // 01.11.2026: die Woche beginnt am 26.10., also vor dem Monatsanfang.
    vi.setSystemTime(new Date(2026, 10, 1, 12, 0, 0));
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('laedt ab dem frueheren von Monats- und Wochenanfang', async () => {
    // Regression: geladen wurde nur ab Monatsanfang. Am Monatsanfang
    // beginnt die Woche davor - ihre Tage fehlten in week_hours.
    await useTimeEntryStore.getState().fetchTodayEntries();

    expect(getTimeEntries).toHaveBeenCalled();
    const params = getTimeEntries.mock.calls[0][0];
    expect(params.von_datum).toBe('2026-10-26');
  });

  it('laedt ab dem Monatsanfang, wenn die Woche spaeter beginnt', async () => {
    vi.setSystemTime(new Date(2026, 10, 15, 12, 0, 0));

    await useTimeEntryStore.getState().fetchTodayEntries();

    const params = getTimeEntries.mock.calls[0][0];
    expect(params.von_datum).toBe('2026-11-01');
  });
});
