import { describe, it, expect, beforeEach, vi } from 'vitest';
import { IDBFactory as FakeIDBFactory } from 'fake-indexeddb';

const clockIn = vi.fn();
const updateTimeEntry = vi.fn();
const deleteTimeEntry = vi.fn();
const startZeitbuchung = vi.fn();
const beendeZeitbuchung = vi.fn();

vi.mock('../../services/timeEntryService', () => ({
  clockIn: (...args: unknown[]) => clockIn(...args),
  updateTimeEntry: (...args: unknown[]) => updateTimeEntry(...args),
  deleteTimeEntry: (...args: unknown[]) => deleteTimeEntry(...args),
}));

vi.mock('../../services/zeitbuchungService', () => ({
  startZeitbuchung: (...args: unknown[]) => startZeitbuchung(...args),
  beendeZeitbuchung: (...args: unknown[]) => beendeZeitbuchung(...args),
}));

vi.mock('../../services/api', () => ({
  getErrorMessage: (e: unknown) => (e instanceof Error ? e.message : 'Fehler'),
  getErrorStatus: (e: unknown) =>
    e && typeof e === 'object' && 'status' in e ? (e as { status: number }).status : 0,
}));

import { drainOutbox } from '../syncEngine';
import { enqueueOp, holeOps, zaehlePending } from '../outbox';

const warte = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/** Fetch-/Server-Fehler mit Status-Nummer (wie im apiClient-Interceptor). */
function fehler(status: number): Error & { status: number } {
  const e = new Error(`HTTP ${status}`) as Error & { status: number };
  e.status = status;
  return e;
}

beforeEach(() => {
  // Frische IndexedDB pro Test statt deleteDatabase-Rennen mit offenen Handles.
  globalThis.indexedDB = new FakeIDBFactory() as unknown as IDBFactory;
  clockIn.mockReset();
  updateTimeEntry.mockReset();
  deleteTimeEntry.mockReset();
});

describe('syncEngine drainOutbox', () => {
  it('spielt alle Ops FIFO nach und raeumt die Queue auf', async () => {
    await enqueueOp('clockin', { typ: 'kommen' });
    await warte(2);
    await enqueueOp('update_notiz', { id: 'e1', notiz: 'Baustelle Nord' });
    await warte(2);
    await enqueueOp('delete', { id: 'e2', grund: 'Verladen' });

    const ergebnis = await drainOutbox();

    expect(ergebnis).toEqual({ gesendet: 3, konflikte: 0, offen: 0, warnungen: [] });
    expect(await holeOps()).toHaveLength(0);
    expect(clockIn).toHaveBeenCalledOnce();
    expect(updateTimeEntry).toHaveBeenCalledWith('e1', 'Baustelle Nord');
    expect(deleteTimeEntry).toHaveBeenCalledWith('e2', 'Verladen');
  });

  it('sammelt die Drift-Warnung nachgespielter Stempel, jeden Text nur einmal', async () => {
    // Regression #37: auch der Offline-Replay muss die Warnung aus der
    // Stempel-Antwort nach oben geben (z. B. falsch gestellte Geräteuhr).
    const warnung =
      'Uhrzeit-Abweichung: Geräteuhr geht 5:00 min vor (Toleranz 2 min). Bitte Geräteuhr synchronisieren.';
    clockIn.mockResolvedValueOnce({ id: 'e1', typ: 'kommen', timestamp: 't', clock_drift_warnung: warnung });
    clockIn.mockResolvedValueOnce({ id: 'e2', typ: 'gehen', timestamp: 't', clock_drift_warnung: warnung });
    clockIn.mockResolvedValueOnce({ id: 'e3', typ: 'kommen', timestamp: 't', clock_drift_warnung: null });

    await enqueueOp('clockin', { typ: 'kommen' });
    await warte(2);
    await enqueueOp('clockin', { typ: 'gehen' });
    await warte(2);
    await enqueueOp('clockin', { typ: 'kommen' });

    const ergebnis = await drainOutbox();

    expect(ergebnis.gesendet).toBe(3);
    expect(ergebnis.warnungen).toEqual([warnung]);
  });

  it('markiert 409/422 als Konflikt und spielt den Rest weiter', async () => {
    clockIn.mockResolvedValueOnce(undefined);
    clockIn.mockRejectedValueOnce(fehler(409)); // Ziel inzwischen geaendert
    clockIn.mockResolvedValueOnce(undefined);

    await enqueueOp('clockin', { typ: 'kommen' });
    await warte(2);
    await enqueueOp('clockin', { typ: 'gehen' });
    await warte(2);
    await enqueueOp('clockin', { typ: 'pause_start' });

    const ergebnis = await drainOutbox();

    expect(ergebnis.gesendet).toBe(2);
    expect(ergebnis.konflikte).toBe(1);
    expect(ergebnis.offen).toBe(0);
    expect(clockIn).toHaveBeenCalledTimes(3); // Drain bricht nicht am Konflikt ab

    const ops = await holeOps();
    expect(ops).toHaveLength(1);
    expect(ops[0].status).toBe('conflict');
    expect(ops[0].meldung).toBe('HTTP 409');
  });

  it('stoppt bei Netzfehler und laesst den Rest pending', async () => {
    clockIn.mockResolvedValueOnce(undefined);
    clockIn.mockRejectedValueOnce(fehler(0)); // Netz weg

    await enqueueOp('clockin', { typ: 'kommen' });
    await warte(2);
    await enqueueOp('clockin', { typ: 'gehen' });
    await warte(2);
    await enqueueOp('clockin', { typ: 'pause_start' });

    const ergebnis = await drainOutbox();

    expect(ergebnis).toEqual({ gesendet: 1, konflikte: 0, offen: 2, warnungen: [] });
    expect(clockIn).toHaveBeenCalledTimes(2); // drittes Op nie versucht
    expect(await zaehlePending()).toBe(2);
  });

  it('markiert 403 als Konflikt (Modul inzwischen abgeschaltet) und spielt den Rest weiter', async () => {
    clockIn.mockRejectedValueOnce(fehler(403)); // Stempeluhr beim Mandanten aus
    updateTimeEntry.mockResolvedValueOnce(undefined);

    await enqueueOp('clockin', { typ: 'kommen' });
    await warte(2);
    await enqueueOp('update_notiz', { id: 'e1', notiz: 'Baustelle Nord' });

    const ergebnis = await drainOutbox();

    expect(ergebnis).toEqual({ gesendet: 1, konflikte: 1, offen: 0, warnungen: [] });
    expect(updateTimeEntry).toHaveBeenCalledOnce(); // Drain bricht am 403 nicht ab

    const ops = await holeOps();
    expect(ops).toHaveLength(1);
    expect(ops[0].status).toBe('conflict');
    expect(ops[0].meldung).toBe('HTTP 403');
  });

  it('nimmt 404 als erledigt (Ziel serverseitig weg)', async () => {
    updateTimeEntry.mockRejectedValueOnce(fehler(404));
    deleteTimeEntry.mockResolvedValueOnce(undefined);

    await enqueueOp('update_notiz', { id: 'weg-1', notiz: 'alt' });
    await warte(2);
    await enqueueOp('delete', { id: 'weg-1', grund: 'Storno' });

    const ergebnis = await drainOutbox();

    expect(ergebnis).toEqual({ gesendet: 2, konflikte: 0, offen: 0, warnungen: [] });
    expect(await holeOps()).toHaveLength(0);
    expect(updateTimeEntry).toHaveBeenCalledWith('weg-1', 'alt');
  });

  it('replayed update_notiz und delete mit den gespeicherten Payloads', async () => {
    updateTimeEntry.mockResolvedValue(undefined);
    deleteTimeEntry.mockResolvedValue(undefined);

    await enqueueOp('update_notiz', { id: 'e9', notiz: 'Material geholt' });
    await warte(2);
    await enqueueOp('delete', { id: 'e10', grund: 'Fehleingabe' });

    await drainOutbox();

    expect(updateTimeEntry).toHaveBeenCalledWith('e9', 'Material geholt');
    expect(deleteTimeEntry).toHaveBeenCalledWith('e10', 'Fehleingabe');
  });

  it('spielt occurred_at_utc bei clockin sowie auftrag_start/auftrag_stop nach', async () => {
    clockIn.mockResolvedValueOnce(undefined);
    startZeitbuchung.mockResolvedValueOnce([]);
    const ts = '2026-12-12T07:15:00.000Z';
    await enqueueOp('clockin', {
      typ: 'kommen',
      occurred_at_utc: ts,
      event_timezone: 'Europe/Berlin',
    });
    await warte(2);
    await enqueueOp('auftrag_start', {
      modus: 'einzelbuchung',
      start: ts,
    });

    const ergebnis = await drainOutbox();

    expect(ergebnis).toEqual({ gesendet: 2, konflikte: 0, offen: 0, warnungen: [] });
    expect(clockIn).toHaveBeenCalledWith(
      expect.objectContaining({
        typ: 'kommen',
        occurred_at_utc: ts,
        event_timezone: 'Europe/Berlin',
      })
    );
    expect(startZeitbuchung).toHaveBeenCalledWith(
      expect.objectContaining({
        modus: 'einzelbuchung',
        start: ts,
      })
    );
  });
});

describe('DST-Grenzen Offline-Replay (Wave 6)', () => {
  it('replayed Spring-forward (29.03.2026) mit byte-identischem occurred_at_utc', async () => {
    clockIn.mockResolvedValue(undefined);
    // 01:30 UTC ist im Berliner lokalen Uebergangsfenster (02:00 -> 03:00).
    const spring = '2026-03-29T01:30:00.000Z';
    const nach = '2026-03-29T09:15:00.000Z';
    await enqueueOp('clockin', { typ: 'kommen', occurred_at_utc: spring, event_timezone: 'Europe/Berlin' });
    await warte(2);
    await enqueueOp('clockin', { typ: 'gehen', occurred_at_utc: nach, event_timezone: 'Europe/Berlin' });

    const ergebnis = await drainOutbox();

    expect(ergebnis).toEqual({ gesendet: 2, konflikte: 0, offen: 0, warnungen: [] });
    expect(clockIn).toHaveBeenNthCalledWith(1, expect.objectContaining({
      typ: 'kommen',
      occurred_at_utc: spring,
      event_timezone: 'Europe/Berlin',
    }));
    expect(clockIn).toHaveBeenNthCalledWith(2, expect.objectContaining({
      typ: 'gehen',
      occurred_at_utc: nach,
      event_timezone: 'Europe/Berlin',
    }));
  });

  it('replayed Fall-back (25.10.2026) FIFO und inhaltlich unveraendert', async () => {
    clockIn.mockResolvedValue(undefined);
    // 00:30 UTC = 02:30 CEST, 01:30 UTC = 02:30 CET (ambiger Stunde).
    const vorUmstellung = '2026-10-25T00:30:00.000Z';
    const nachUmstellung = '2026-10-25T01:30:00.000Z';
    await enqueueOp('clockin', { typ: 'kommen', occurred_at_utc: vorUmstellung, event_timezone: 'Europe/Berlin' });
    await warte(2);
    await enqueueOp('clockin', { typ: 'gehen', occurred_at_utc: nachUmstellung, event_timezone: 'Europe/Berlin' });

    const ergebnis = await drainOutbox();

    expect(ergebnis).toEqual({ gesendet: 2, konflikte: 0, offen: 0, warnungen: [] });
    expect(clockIn).toHaveBeenNthCalledWith(1, expect.objectContaining({
      occurred_at_utc: vorUmstellung,
      event_timezone: 'Europe/Berlin',
    }));
    expect(clockIn).toHaveBeenNthCalledWith(2, expect.objectContaining({
      occurred_at_utc: nachUmstellung,
      event_timezone: 'Europe/Berlin',
    }));
  });
});
