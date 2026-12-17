import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';

const clockIn = vi.fn();
const getTodayEntries = vi.fn();
const getTimeEntries = vi.fn();
const enqueueOp = vi.fn();

vi.mock('../../services', () => ({
  clockIn: (...args: unknown[]) => clockIn(...args),
  getTodayEntries: (...args: unknown[]) => getTodayEntries(...args),
  getTimeEntries: (...args: unknown[]) => getTimeEntries(...args),
  updateTimeEntry: vi.fn(),
  deleteTimeEntry: vi.fn(),
  getErrorMessage: (e: unknown) => (e instanceof Error ? e.message : 'Fehler'),
}));

vi.mock('../../offline/outbox', () => ({
  enqueueOp: (...args: unknown[]) => enqueueOp(...args),
}));

import { useTimeEntryStore } from '../timeEntryStore';

describe('timeEntryStore', () => {
  beforeEach(() => {
    // node-Environment: navigator.onLine ist undefined, nicht false -
    // ohne true nimmt der Store istOffline() an und faehrt nicht fetchen.
    (navigator as { onLine: boolean }).onLine = true;
    useTimeEntryStore.getState().reset();
    clockIn.mockReset();
    enqueueOp.mockReset();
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

  it('gibt die Stempel-Antwort zurueck, auch mit Clock-Drift-Warnung (#37)', async () => {
    // Regression: performClockIn verwarf den Rueckgabewert von clockIn, die
    // Warnung des Servers (Geraeteuhr weicht ab) kam nie im UI an.
    const antwort = {
      id: 'e1',
      typ: 'kommen',
      timestamp: '2026-11-01T11:00:00Z',
      clock_drift_warnung:
        'Uhrzeit-Abweichung: Geräteuhr geht 5:00 min vor (Toleranz 2 min). Bitte Geräteuhr synchronisieren.',
    };
    clockIn.mockResolvedValueOnce(antwort);

    await expect(useTimeEntryStore.getState().performClockIn({ typ: 'kommen' })).resolves.toBe(
      antwort
    );
  });

  it('liefert offline keine Antwort: der Stempel landet nur in der Outbox', async () => {
    (navigator as { onLine: boolean }).onLine = false;

    await expect(useTimeEntryStore.getState().performClockIn({ typ: 'kommen' })).resolves.toBeUndefined();
    expect(clockIn).not.toHaveBeenCalled();
    expect(enqueueOp).toHaveBeenCalledOnce();
  });
});
