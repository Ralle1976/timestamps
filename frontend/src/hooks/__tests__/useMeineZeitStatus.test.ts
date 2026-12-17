import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';

const { serviceMocks } = vi.hoisted(() => ({
  serviceMocks: { getMeineZeitStatus: vi.fn() },
}));

vi.mock('../../services', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../services')>()),
  getMeineZeitStatus: serviceMocks.getMeineZeitStatus,
}));

import { beobachteMeineZeitStatus, naechsteRuhezeitAnfrageMs } from '../useMeineZeitStatus';

const JETZT = Date.parse('2026-12-16T22:00:00Z');
const isoIn = (ms: number) => new Date(JETZT + ms).toISOString();

const aktiv = (freiAbMs: number) => ({
  erfasst_eigene_zeit: true,
  darf_stempeln: true,
  ist_readonly: false,
  status: 'ruht' as const,
  letzter_eintrag_typ: 'gehen',
  letzter_eintrag_am: null,
  heute_eintraege: 1,
  ruhezeit_aktiv: true,
  ruhezeit_frei_ab: isoIn(freiAbMs),
  arbzg_zeitzone: 'Europe/Berlin',
});
const frei = { ...aktiv(0), ruhezeit_aktiv: false, ruhezeit_frei_ab: null };
const gesperrt = expect.objectContaining({ ruhezeit_aktiv: true });
const entsperrt = expect.objectContaining({ ruhezeit_aktiv: false });

let stop: (() => void) | undefined;
const setStatus = vi.fn();
const starten = () => {
  stop = beobachteMeineZeitStatus(setStatus);
};
// Node-Environment ohne DOM: die drei Ereignisziele des Watchers als EventTarget.
const sichtbar = (zustand: string) => Object.assign(document, { visibilityState: zustand });
// Offene Promises der Antworten abwarten, ohne selbst Zeit zu verbrauchen.
const spuelen = async () => {
  for (let i = 0; i < 10; i++) await Promise.resolve();
};

beforeEach(() => {
  vi.useFakeTimers();
  vi.setSystemTime(JETZT);
  vi.stubGlobal('document', Object.assign(new EventTarget(), { visibilityState: 'visible' }));
  vi.stubGlobal('window', new EventTarget());
  setStatus.mockReset();
  serviceMocks.getMeineZeitStatus.mockReset();
});

afterEach(() => {
  stop?.();
  stop = undefined;
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe('naechsteRuhezeitAnfrageMs', () => {
  it('fragt kurz nach frei_ab nach und nicht frueher', () => {
    expect(naechsteRuhezeitAnfrageMs(isoIn(12_000), JETZT)).toBe(15_000);
  });

  it('kaemmt lange Ruhezeiten auf das Kontrollintervall (kein setTimeout-Ueberlauf)', () => {
    expect(naechsteRuhezeitAnfrageMs(isoIn(11 * 3600_000), JETZT)).toBe(300_000);
  });

  it('haelt Abstand, wenn die Geraeteuhr vor ist (frei_ab scheinbar vorbei)', () => {
    expect(naechsteRuhezeitAnfrageMs(isoIn(-5_000), JETZT)).toBe(10_000);
    // Genau im Puffer: kein 0-ms-Timer.
    expect(naechsteRuhezeitAnfrageMs(isoIn(-3_000), JETZT)).toBe(10_000);
  });

  it('verdoppelt den Abstand, solange dasselbe Ende als aktiv gemeldet wird - hoechstens KONTROLL_MS', () => {
    expect(naechsteRuhezeitAnfrageMs(isoIn(-60_000), JETZT, 1)).toBe(20_000);
    expect(naechsteRuhezeitAnfrageMs(isoIn(-60_000), JETZT, 4)).toBe(160_000);
    expect(naechsteRuhezeitAnfrageMs(isoIn(-60_000), JETZT, 5)).toBe(300_000);
    // Vor dem Ende zaehlt der Zaehler nicht.
    expect(naechsteRuhezeitAnfrageMs(isoIn(60_000), JETZT, 9)).toBe(63_000);
  });

  it('wartet das Kontrollintervall bei fehlendem oder unlesbarem Ende', () => {
    expect(naechsteRuhezeitAnfrageMs(null, JETZT)).toBe(300_000);
    expect(naechsteRuhezeitAnfrageMs('kein-datum', JETZT)).toBe(300_000);
  });
});

describe('beobachteMeineZeitStatus', () => {
  it('loest die Sperre von selbst, sobald die Ruhezeit abgelaufen ist (#42)', async () => {
    serviceMocks.getMeineZeitStatus.mockResolvedValueOnce(aktiv(12_000)).mockResolvedValue(frei);
    starten();
    await spuelen();
    expect(setStatus).toHaveBeenLastCalledWith(gesperrt);
    expect(vi.getTimerCount()).toBe(1);

    await vi.advanceTimersByTimeAsync(14_999);
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(1);

    await vi.advanceTimersByTimeAsync(1);
    await spuelen();
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(2);
    expect(setStatus).toHaveBeenLastCalledWith(entsperrt);
    expect(vi.getTimerCount()).toBe(0);

    // Nach der Freigabe wird nicht weitergefragt.
    await vi.advanceTimersByTimeAsync(3600_000);
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(2);
  });

  it('fragt nach NACHFRAGEN_MS weiter und dann in wachsendem Abstand, solange der Server die Ruhezeit als aktiv meldet', async () => {
    serviceMocks.getMeineZeitStatus.mockResolvedValue(aktiv(-60_000));
    starten();
    await spuelen();

    await vi.advanceTimersByTimeAsync(9_999);
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(1);

    await vi.advanceTimersByTimeAsync(1);
    await spuelen();
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(2);

    await vi.advanceTimersByTimeAsync(19_999);
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(2);

    await vi.advanceTimersByTimeAsync(1);
    await spuelen();
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(3);

    await vi.advanceTimersByTimeAsync(40_000);
    await spuelen();
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(4);
    expect(setStatus).toHaveBeenLastCalledWith(gesperrt);
  });

  it('kontrolliert lange Ruhezeiten spaetestens alle KONTROLL_MS', async () => {
    serviceMocks.getMeineZeitStatus.mockResolvedValue(aktiv(11 * 3600_000));
    starten();
    await spuelen();

    await vi.advanceTimersByTimeAsync(299_999);
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(1);

    await vi.advanceTimersByTimeAsync(1);
    await spuelen();
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(2);
  });

  it('behält bei fehlgeschlagener Anfrage den letzten Stand und versucht es erneut', async () => {
    serviceMocks.getMeineZeitStatus
      .mockResolvedValueOnce(aktiv(-60_000))
      .mockRejectedValueOnce(new Error('Network Error'))
      .mockResolvedValue(frei);
    starten();
    await spuelen();
    expect(setStatus).toHaveBeenCalledTimes(1);

    await vi.advanceTimersByTimeAsync(10_000);
    await spuelen();
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(2);
    expect(setStatus).toHaveBeenCalledTimes(1);
    expect(vi.getTimerCount()).toBe(1);

    await vi.advanceTimersByTimeAsync(10_000);
    await spuelen();
    expect(setStatus).toHaveBeenLastCalledWith(entsperrt);
    expect(vi.getTimerCount()).toBe(0);
  });

  it('ohne angezeigte Sperre wird nach einem Fehler nicht weitergefragt', async () => {
    serviceMocks.getMeineZeitStatus.mockRejectedValue(new Error('Network Error'));
    starten();
    await spuelen();
    expect(setStatus).not.toHaveBeenCalled();
    expect(vi.getTimerCount()).toBe(0);
  });

  it('laedt bei Rueckkehr in die App und wenn das Netz wieder da ist - nur waehrend der Sperre', async () => {
    serviceMocks.getMeineZeitStatus.mockResolvedValue(aktiv(3600_000));
    starten();
    await spuelen();

    for (const ereignis of [
      () => document.dispatchEvent(new Event('visibilitychange')),
      () => window.dispatchEvent(new Event('focus')),
      () => window.dispatchEvent(new Event('online')),
    ]) {
      ereignis();
      await spuelen();
      // Der neue Versuch ersetzt den wartenden Timer, statt einen zweiten zu stellen.
      expect(vi.getTimerCount()).toBe(1);
    }
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(4);

    // Versteckter Tab: kein zurueckgekehrter Nutzer.
    sichtbar('hidden');
    document.dispatchEvent(new Event('visibilitychange'));
    window.dispatchEvent(new Event('focus'));
    await spuelen();
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(4);

    sichtbar('visible');
    serviceMocks.getMeineZeitStatus.mockResolvedValue(frei);
    document.dispatchEvent(new Event('visibilitychange'));
    await spuelen();
    expect(setStatus).toHaveBeenLastCalledWith(entsperrt);
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(5);

    // Ohne Sperre loesen die Ereignisse nichts mehr aus.
    document.dispatchEvent(new Event('visibilitychange'));
    window.dispatchEvent(new Event('focus'));
    window.dispatchEvent(new Event('online'));
    await spuelen();
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(5);
  });

  it('haelt auch eine Sperre ohne genanntes Ende aktuell', async () => {
    serviceMocks.getMeineZeitStatus.mockResolvedValue({ ...aktiv(0), ruhezeit_frei_ab: undefined });
    starten();
    await spuelen();
    expect(setStatus).toHaveBeenLastCalledWith(gesperrt);
    expect(vi.getTimerCount()).toBe(1);

    await vi.advanceTimersByTimeAsync(299_999);
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(1);
    await spuelen();
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(2);

    serviceMocks.getMeineZeitStatus.mockResolvedValue(frei);
    window.dispatchEvent(new Event('online'));
    await spuelen();
    expect(setStatus).toHaveBeenLastCalledWith(entsperrt);
    expect(vi.getTimerCount()).toBe(0);
  });

  it('uebernimmt die noch angezeigte Sperre in einen neu gestarteten Lauf, auch wenn dessen erste Anfrage fehlschlaegt', async () => {
    serviceMocks.getMeineZeitStatus
      .mockRejectedValueOnce(new Error('Network Error'))
      .mockResolvedValue(frei);
    // Die Anzeige zeigt die Sperre noch aus dem vorigen Lauf.
    stop = beobachteMeineZeitStatus(setStatus, () => ({ freiAb: isoIn(3600_000) }));
    await spuelen();
    expect(vi.getTimerCount()).toBe(1);

    // Ohne die Uebergabe gaeben Rueckkehr und Timer nichts mehr her.
    serviceMocks.getMeineZeitStatus.mockRejectedValueOnce(new Error('Network Error'));
    window.dispatchEvent(new Event('online'));
    await spuelen();
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(2);
    expect(vi.getTimerCount()).toBe(1);

    await vi.advanceTimersByTimeAsync(300_000);
    await spuelen();
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(3);
    expect(setStatus).toHaveBeenLastCalledWith(entsperrt);
    expect(vi.getTimerCount()).toBe(0);
  });

  it('laesst eine ueberholte Antwort die Sperre nicht zurueckkommen', async () => {
    let spaeteAntwort: (wert: unknown) => void = () => {};
    serviceMocks.getMeineZeitStatus
      .mockResolvedValueOnce(aktiv(-60_000))
      .mockImplementationOnce(
        () =>
          new Promise((loesen) => {
            spaeteAntwort = loesen;
          })
      )
      .mockResolvedValue(frei);
    starten();
    await spuelen();
    await vi.advanceTimersByTimeAsync(10_000); // zweite Anfrage bleibt offen
    window.dispatchEvent(new Event('focus')); // dritte Anfrage ueberholt sie
    await spuelen();
    expect(setStatus).toHaveBeenLastCalledWith(entsperrt);
    expect(vi.getTimerCount()).toBe(0);

    spaeteAntwort(aktiv(-60_000));
    await spuelen();
    expect(setStatus).toHaveBeenLastCalledWith(entsperrt);
    expect(vi.getTimerCount()).toBe(0);
  });

  it('stoppt beim Aufraeumen Timer, Ereignisse und ausstehende Antworten', async () => {
    let spaeteAntwort: (wert: unknown) => void = () => {};
    serviceMocks.getMeineZeitStatus
      .mockResolvedValueOnce(aktiv(3600_000))
      .mockImplementationOnce(
        () =>
          new Promise((loesen) => {
            spaeteAntwort = loesen;
          })
      );
    starten();
    await spuelen();
    window.dispatchEvent(new Event('online'));
    await spuelen();
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(2);

    stop?.();
    spaeteAntwort(frei);
    await spuelen();
    await vi.advanceTimersByTimeAsync(3600_000);
    document.dispatchEvent(new Event('visibilitychange'));
    window.dispatchEvent(new Event('focus'));
    window.dispatchEvent(new Event('online'));
    await spuelen();
    expect(setStatus).toHaveBeenCalledTimes(1);
    expect(serviceMocks.getMeineZeitStatus).toHaveBeenCalledTimes(2);
    expect(vi.getTimerCount()).toBe(0);
  });
});
