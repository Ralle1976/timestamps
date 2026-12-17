import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';

const clockIn = vi.fn();
const getTodayEntries = vi.fn();
const getTimeEntries = vi.fn();
const getMeineZeitStatus = vi.fn();
const enqueueOp = vi.fn();

vi.mock('../../services', () => ({
  clockIn: (...args: unknown[]) => clockIn(...args),
  getTodayEntries: (...args: unknown[]) => getTodayEntries(...args),
  getTimeEntries: (...args: unknown[]) => getTimeEntries(...args),
  getMeineZeitStatus: (...args: unknown[]) => getMeineZeitStatus(...args),
  updateTimeEntry: vi.fn(),
  deleteTimeEntry: vi.fn(),
  getErrorMessage: (e: unknown) => (e instanceof Error ? e.message : 'Fehler'),
  getErrorStatus: (e: { response?: { status?: number } }) => e.response?.status ?? 0,
}));

vi.mock('../../offline/outbox', () => ({
  enqueueOp: (...args: unknown[]) => enqueueOp(...args),
}));

import { useTimeEntryStore } from '../timeEntryStore';

/** Ablehnung des Servers mit HTTP-Status, so wie axios sie wirft. */
const serverAblehnung = (status: number, meldung: string) =>
  Object.assign(new Error(meldung), { isAxiosError: true, response: { status } });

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
    getMeineZeitStatus.mockReset();
    getTodayEntries.mockResolvedValue([]);
    getTimeEntries.mockResolvedValue([]);
    getMeineZeitStatus.mockRejectedValue(new Error('kein Status'));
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

  it.each([[422], [409]])(
    'zieht den Server-Stand nach, wenn der Server den Stempel ablehnt (HTTP %i, #93)',
    async (status) => {
      // Regression: im Fehlerpfad wurde die History nicht neu geladen. Die Karte
      // bot weiter "Arbeit starten", obwohl ein zweites Geraet bereits gestempelt
      // hatte (422 des Stempelfolge-Gates) - Pause/Feierabend kamen erst nach
      // einem Neuladen.
      const meldung = 'Bereits eingestempelt — bitte zuerst Pause starten oder ausstempeln.';
      clockIn.mockRejectedValueOnce(serverAblehnung(status, meldung));
      const kommenVomZweitenGeraet = {
        id: 'e2',
        typ: 'kommen',
        timestamp: new Date(2026, 10, 1, 8, 0, 0).toISOString(),
      };
      getTodayEntries.mockResolvedValue([kommenVomZweitenGeraet]);
      getTimeEntries.mockResolvedValue([kommenVomZweitenGeraet]);
      const { historyVon, historyBis } = useTimeEntryStore.getState();

      await expect(
        useTimeEntryStore.getState().performClockIn({ typ: 'kommen' })
      ).rejects.toThrow(meldung);

      // Meldung sofort, das Nachziehen laeuft im Hintergrund.
      expect(useTimeEntryStore.getState().isClockingIn).toBe(false);
      expect(useTimeEntryStore.getState().error).toBe(meldung);

      await vi.waitFor(() => {
        expect(useTimeEntryStore.getState().currentStatus).toBe('checked_in');
      });
      // Karte (Status), Tagesliste und Statistiken; Liste der Zeiterfassungs-Seite.
      expect(getTodayEntries).toHaveBeenCalledOnce();
      expect(getTimeEntries).toHaveBeenCalledWith(
        expect.objectContaining({ limit: 50, von_datum: historyVon, bis_datum: historyBis })
      );
      expect(useTimeEntryStore.getState().error).toBe(meldung);
    }
  );

  it('zieht auch nach, waehrend der Seitenaufruf noch laedt (#93)', async () => {
    // Regression: Die Lade-Sperre liess das Nachziehen ins Leere laufen, wenn
    // von der Seite schon ein Laden lief (App gerade geoeffnet, langsames Netz).
    // Dessen spaete Antwort mit altem Stand darf den Karten-Stand ausserdem
    // nicht zurueckdrehen.
    const meldung = 'Bereits eingestempelt — bitte zuerst Pause starten oder ausstempeln.';
    let seitenAntwort: (eintraege: unknown[]) => void = () => {};
    getTodayEntries.mockReturnValueOnce(
      new Promise((loesen) => {
        seitenAntwort = loesen;
      })
    );
    const seitenLaden = useTimeEntryStore.getState().fetchTodayEntries();
    expect(useTimeEntryStore.getState().isLoadingEntries).toBe(true);

    clockIn.mockRejectedValueOnce(serverAblehnung(422, meldung));
    const kommenVomZweitenGeraet = {
      id: 'e2',
      typ: 'kommen',
      timestamp: new Date(2026, 10, 1, 8, 0, 0).toISOString(),
    };
    getTodayEntries.mockResolvedValue([kommenVomZweitenGeraet]);
    getTimeEntries.mockResolvedValue([kommenVomZweitenGeraet]);

    await expect(
      useTimeEntryStore.getState().performClockIn({ typ: 'kommen' })
    ).rejects.toThrow(meldung);

    await vi.waitFor(() => {
      expect(useTimeEntryStore.getState().currentStatus).toBe('checked_in');
    });

    seitenAntwort([]);
    await seitenLaden;
    expect(useTimeEntryStore.getState().currentStatus).toBe('checked_in');
    expect(useTimeEntryStore.getState().isLoadingEntries).toBe(false);
  });

  it('dreht die Karte nicht zurueck, wenn das Nachziehen erst nach einem erfolgreichen Stempel antwortet (#93)', async () => {
    const kommen = {
      id: 'e2',
      typ: 'kommen',
      timestamp: new Date(2026, 10, 1, 8, 0, 0).toISOString(),
    };
    // Spaeter als "kommen": gleiche Zeitstempel kippen die Reihenfolge in der Statistik.
    const gehen = {
      id: 'e3',
      typ: 'gehen',
      timestamp: new Date(2026, 10, 1, 17, 0, 0).toISOString(),
    };
    let nachzugAntwort: (eintraege: unknown[]) => void = () => {};
    clockIn.mockRejectedValueOnce(
      serverAblehnung(422, 'Bereits eingestempelt — bitte zuerst Pause starten oder ausstempeln.')
    );
    getTodayEntries.mockReturnValueOnce(
      new Promise((loesen) => {
        nachzugAntwort = loesen;
      })
    );
    getTimeEntries.mockResolvedValue([kommen]);
    await expect(
      useTimeEntryStore.getState().performClockIn({ typ: 'kommen' })
    ).rejects.toThrow('Bereits eingestempelt');
    // Das Nachziehen ist unterwegs und wartet auf die Tagesliste.
    expect(getTodayEntries).toHaveBeenCalledOnce();

    // Das Nachziehen ist noch unterwegs; der naechste Stempel geht durch.
    clockIn.mockResolvedValueOnce(gehen);
    getTodayEntries.mockResolvedValue([gehen, kommen]);
    getTimeEntries.mockResolvedValue([gehen, kommen]);
    await expect(useTimeEntryStore.getState().performClockIn({ typ: 'gehen' })).resolves.toBe(
      gehen
    );
    expect(useTimeEntryStore.getState().currentStatus).toBe('checked_out');

    nachzugAntwort([kommen]);
    await vi.advanceTimersByTimeAsync(0);
    expect(useTimeEntryStore.getState().currentStatus).toBe('checked_out');
  });

  it.each([[429], [500]])(
    'laedt bei HTTP %i nicht nach: der Server hat nicht nach seinem Stand entschieden',
    async (status) => {
      clockIn.mockRejectedValueOnce(serverAblehnung(status, 'Andere Ablehnung'));

      await expect(
        useTimeEntryStore.getState().performClockIn({ typ: 'kommen' })
      ).rejects.toThrow('Andere Ablehnung');

      expect(getTodayEntries).not.toHaveBeenCalled();
      expect(getTimeEntries).not.toHaveBeenCalled();
      expect(useTimeEntryStore.getState().error).toBe('Andere Ablehnung');
    }
  );

  it('laedt bei Netzwerkfehler nicht nach: der Stempel liegt in der Outbox', async () => {
    clockIn.mockRejectedValueOnce(Object.assign(new Error('Network Error'), { code: 'ERR_NETWORK' }));

    await expect(
      useTimeEntryStore.getState().performClockIn({ typ: 'kommen' })
    ).resolves.toBeUndefined();

    expect(enqueueOp).toHaveBeenCalledOnce();
    expect(getTodayEntries).not.toHaveBeenCalled();
    expect(getTimeEntries).not.toHaveBeenCalled();
    expect(useTimeEntryStore.getState().currentStatus).toBe('checked_in');
  });

  it('liefert offline keine Antwort: der Stempel landet nur in der Outbox', async () => {
    (navigator as { onLine: boolean }).onLine = false;

    await expect(useTimeEntryStore.getState().performClockIn({ typ: 'kommen' })).resolves.toBeUndefined();
    expect(clockIn).not.toHaveBeenCalled();
    expect(enqueueOp).toHaveBeenCalledOnce();
  });

  // --- #92: Der Stempel-Status kommt vom Server (Blick des Stempelfolge-Gates),
  // nicht aus dem Statistikfenster - dessen Ableitung bietet Knöpfe, die das
  // Gate ablehnt. -------------------------------------------------------------

  it('uebernimmt "ruht" trotz offenem Stempel im Statistikfenster (#92)', async () => {
    // Kommen vom Montag liegt im Fenster, das Gate zaehlt aber nur seit gestern:
    // die Fenster-Ableitung bot Pause und Feierabend an, beide lehnt der Server ab.
    getTimeEntries.mockResolvedValue([
      { id: 'e1', typ: 'kommen', timestamp: '2026-10-26T07:00:00Z' },
    ]);
    getMeineZeitStatus.mockResolvedValue({ status: 'ruht' });

    await useTimeEntryStore.getState().fetchTodayEntries();

    expect(useTimeEntryStore.getState().currentStatus).toBe('checked_out');
  });

  it('zeigt einen laufenden Stempel vor dem Statistikfenster (#92)', async () => {
    getTimeEntries.mockResolvedValue([]);
    getMeineZeitStatus.mockResolvedValue({ status: 'laeuft' });

    await useTimeEntryStore.getState().fetchTodayEntries();

    expect(useTimeEntryStore.getState().currentStatus).toBe('checked_in');
  });

  it('mappt die Server-Pause auf "in Pause"', async () => {
    getMeineZeitStatus.mockResolvedValue({ status: 'pause' });

    await useTimeEntryStore.getState().fetchTodayEntries();

    expect(useTimeEntryStore.getState().currentStatus).toBe('on_break');
  });

  it('bleibt bei gescheitertem Status-Abruf bei der Fenster-Ableitung', async () => {
    getTimeEntries.mockResolvedValue([
      { id: 'e1', typ: 'kommen', timestamp: '2026-11-01T11:00:00Z' },
    ]);

    await useTimeEntryStore.getState().fetchTodayEntries();

    expect(useTimeEntryStore.getState().currentStatus).toBe('checked_in');
  });

  it('bleibt bei unbekanntem Server-Status bei der Fenster-Ableitung', async () => {
    // Ein Status, den der Store nicht kennt, darf nicht als "ruht" gelten -
    // sonst verschwindet der Pause-Knopf trotz laufender Arbeitszeit.
    getTimeEntries.mockResolvedValue([
      { id: 'e1', typ: 'kommen', timestamp: '2026-11-01T11:00:00Z' },
    ]);
    getMeineZeitStatus.mockResolvedValue({ status: 'arbeitet' } as never);

    await useTimeEntryStore.getState().fetchTodayEntries();

    expect(useTimeEntryStore.getState().currentStatus).toBe('checked_in');
  });
});
