import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { AntragResponse } from '../../types';

const getAntraege = vi.fn();
const createAntrag = vi.fn();
const approveAntrag = vi.fn();
const withdrawAntrag = vi.fn();
const proposeAntragGegenvorschlag = vi.fn();
const acceptAntragGegenvorschlag = vi.fn();
const rejectAntragGegenvorschlag = vi.fn();

vi.mock('../../services', () => ({
  getAntraege: (...args: unknown[]) => getAntraege(...args),
  createAntrag: (...args: unknown[]) => createAntrag(...args),
  approveAntrag: (...args: unknown[]) => approveAntrag(...args),
  withdrawAntrag: (...args: unknown[]) => withdrawAntrag(...args),
  proposeAntragGegenvorschlag: (...args: unknown[]) => proposeAntragGegenvorschlag(...args),
  acceptAntragGegenvorschlag: (...args: unknown[]) => acceptAntragGegenvorschlag(...args),
  rejectAntragGegenvorschlag: (...args: unknown[]) => rejectAntragGegenvorschlag(...args),
  getErrorMessage: (e: unknown) => (e instanceof Error ? e.message : 'Fehler'),
}));

import { useAntragStore } from '../antragStore';

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function makeAntrag(id: string, status: AntragResponse['status']): AntragResponse {
  return {
    id,
    typ: 'urlaub',
    von_datum: '2026-07-06',
    bis_datum: '2026-07-10',
    status,
    created_at: '2026-07-01T09:00:00Z',
  };
}

describe('antragStore (#309)', () => {
  beforeEach(() => {
    useAntragStore.getState().reset();
    getAntraege.mockReset();
    createAntrag.mockReset();
    approveAntrag.mockReset();
    withdrawAntrag.mockReset();
    proposeAntragGegenvorschlag.mockReset();
    acceptAntragGegenvorschlag.mockReset();
    rejectAntragGegenvorschlag.mockReset();
  });

  it('lässt den zuletzt gewählten Filter gewinnen und verwirft veraltete Antworten während isLoading', async () => {
    const reqGenehmigt = deferred<AntragResponse[]>();
    const reqAbgelehnt = deferred<AntragResponse[]>();
    const signals: Array<AbortSignal | undefined> = [];

    getAntraege
      .mockImplementationOnce((_filter: unknown, signal?: AbortSignal) => {
        signals.push(signal);
        return reqGenehmigt.promise;
      })
      .mockImplementationOnce((_filter: unknown, signal?: AbortSignal) => {
        signals.push(signal);
        return reqAbgelehnt.promise;
      });

    const p1 = useAntragStore.getState().fetchAntraege('genehmigt');
    expect(useAntragStore.getState().isLoading).toBe(true);
    expect(useAntragStore.getState().statusFilter).toBe('genehmigt');

    const p2 = useAntragStore.getState().fetchAntraege('abgelehnt');
    expect(signals[0]?.aborted).toBe(true);
    expect(signals[1]?.aborted).toBe(false);
    expect(useAntragStore.getState().statusFilter).toBe('abgelehnt');

    const genehmigtItem = makeAntrag('a-gen', 'genehmigt');
    const abgelehntItem = makeAntrag('a-abg', 'abgelehnt');

    // Selbst wenn eine ältere Anfrage noch auflöst, darf sie weder Filter noch Liste überschreiben.
    reqGenehmigt.resolve([genehmigtItem]);
    await p1;
    expect(useAntragStore.getState().statusFilter).toBe('abgelehnt');
    expect(useAntragStore.getState().antraege).toEqual([]);
    expect(useAntragStore.getState().isLoading).toBe(true);

    reqAbgelehnt.resolve([abgelehntItem]);
    await p2;
    expect(useAntragStore.getState().statusFilter).toBe('abgelehnt');
    expect(useAntragStore.getState().antraege).toEqual([abgelehntItem]);
    expect(useAntragStore.getState().isLoading).toBe(false);
  });

  it('aktualisiert die Liste nach einer Aktion auch bei laufender Listenanfrage', async () => {
    const offenerAntrag = makeAntrag('a-open', 'offen');
    const zurueckgezogen = makeAntrag('a-open', 'zurückgezogen');

    const staleListReq = deferred<AntragResponse[]>();
    const freshListReq = deferred<AntragResponse[]>();

    getAntraege
      .mockImplementationOnce(() => staleListReq.promise)
      .mockImplementationOnce(() => freshListReq.promise);
    withdrawAntrag.mockResolvedValueOnce(zurueckgezogen);

    const listPromise = useAntragStore.getState().fetchAntraege('offen');
    expect(useAntragStore.getState().isLoading).toBe(true);

    const withdrawPromise = useAntragStore.getState().withdraw('a-open');
    // Erst nach dem PATCH wird die neue Listenanfrage angestoßen.
    await vi.waitFor(() => {
      expect(getAntraege).toHaveBeenCalledTimes(2);
    });

    // Alte Listenanfrage von vor dem Rückzug kommt verspätet an und muss ignoriert werden.
    staleListReq.resolve([offenerAntrag]);
    await listPromise;
    expect(useAntragStore.getState().antraege).toEqual([]);

    // Neue Listenanfrage liefert den Stand nach dem Rückzug.
    freshListReq.resolve([]);
    await withdrawPromise;
    expect(useAntragStore.getState().antraege).toEqual([]);
    expect(useAntragStore.getState().isLoading).toBe(false);
    expect(useAntragStore.getState().isProcessing).toBe(false);
  });

  it('ignoriert verspätete Fehler einer abgebrochenen Listenanfrage', async () => {
    const failedOld = deferred<AntragResponse[]>();
    const freshOk = deferred<AntragResponse[]>();
    const okItem = makeAntrag('a-ok', 'offen');

    getAntraege
      .mockImplementationOnce(() => failedOld.promise)
      .mockImplementationOnce(() => freshOk.promise);

    const p1 = useAntragStore.getState().fetchAntraege('genehmigt');
    const p2 = useAntragStore.getState().fetchAntraege('offen');

    failedOld.reject(new Error('Veralteter Fehler'));
    await p1;
    expect(useAntragStore.getState().error).toBeNull();
    expect(useAntragStore.getState().isLoading).toBe(true);

    freshOk.resolve([okItem]);
    await p2;
    expect(useAntragStore.getState().error).toBeNull();
    expect(useAntragStore.getState().antraege).toEqual([okItem]);
    expect(useAntragStore.getState().isLoading).toBe(false);
  });
});
