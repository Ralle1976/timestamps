import { describe, it, expect, beforeEach } from 'vitest';
import { IDBFactory as FakeIDBFactory } from 'fake-indexeddb';

import {
  enqueueOp,
  holeOps,
  zaehlePending,
  zaehleKonflikte,
  markiereKonflikt,
  entferneOp,
  verwerfeOp,
} from '../outbox';

/** Reale Wartezeit: garantiert verschiedene createdAt-ISO-Strings (ms-Aufloesung). */
const warte = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

beforeEach(() => {
  // Frische IndexedDB pro Test statt deleteDatabase-Rennen mit offenen Handles.
  globalThis.indexedDB = new FakeIDBFactory() as unknown as IDBFactory;
});

describe('outbox', () => {
  it('legt Ops in die Queue und liest sie FIFO zurueck', async () => {
    await enqueueOp('clockin', { typ: 'kommen' });
    await warte(2);
    await enqueueOp('update_notiz', { id: 'e1', notiz: 'Nachmittag' });
    await warte(2);
    await enqueueOp('delete', { id: 'e2', grund: 'Storno' });

    const ops = await holeOps();

    expect(ops.map((op) => op.typ)).toEqual(['clockin', 'update_notiz', 'delete']);
    expect(ops.every((op) => op.status === 'pending')).toBe(true);
    expect(ops[1].payload).toEqual({ id: 'e1', notiz: 'Nachmittag' });
  });

  it('zaehlt pending und Konflikte getrennt', async () => {
    await enqueueOp('clockin', { typ: 'kommen' });
    await warte(2);
    const b = await enqueueOp('delete', { id: 'e1', grund: 'Storno' });

    await markiereKonflikt(b.id, 'Eintrag inzwischen storniert');

    expect(await zaehlePending()).toBe(1);
    expect(await zaehleKonflikte()).toBe(1);

    const ops = await holeOps();
    const konflikt = ops.find((op) => op.id === b.id);
    expect(konflikt?.status).toBe('conflict');
    expect(konflikt?.meldung).toBe('Eintrag inzwischen storniert');
  });

  it('entfernt erledigte Ops und verwirft Konflikt-Ops nur explizit', async () => {
    const a = await enqueueOp('clockin', { typ: 'kommen' });
    await warte(2);
    const b = await enqueueOp('delete', { id: 'e1', grund: 'Storno' });

    await markiereKonflikt(b.id, 'Konflikt');
    await entferneOp(a.id); // erfolgreich nachgespielt
    expect(await holeOps()).toHaveLength(1);

    await verwerfeOp(b.id); // Nutzer-Entscheidung
    expect(await holeOps()).toHaveLength(0);
    expect(await zaehlePending()).toBe(0);
    expect(await zaehleKonflikte()).toBe(0);
  });

  it('ignoriert markiereKonflikt fuer unbekannte IDs', async () => {
    await expect(markiereKonflikt('gibt-es-nicht', 'egal')).resolves.toBeUndefined();
    expect(await holeOps()).toHaveLength(0);
  });
});

describe('Quota-Schutz (Wave 6)', () => {
  /** IndexedDB.open, das mit QuotaExceededError fehlschlaegt. */
  function quotaIdb(): IDBFactory {
    const req: Partial<IDBOpenDBRequest> = {
      error: new DOMException('Geraetespeicher voll', 'QuotaExceededError'),
    };
    return {
      open: () => {
        const request = req as IDBOpenDBRequest;
        setTimeout(() => {
          request.onerror?.(new Event('error'));
        }, 0);
        return request as IDBOpenDBRequest;
      },
    } as unknown as IDBFactory;
  }

  it('haelt Ops bei QuotaExceededError im Arbeitsspeicher (nichts geht verloren)', async () => {
    const a = await enqueueOp('clockin', { typ: 'kommen' });
    await warte(2);
    globalThis.indexedDB = quotaIdb();
    const b = await enqueueOp('clockin', { typ: 'gehen' });
    expect(b.id).not.toBe(a.id);

    // holeOps liest IDB (leer wegen Quota) + Fallback gemischt-FIFO
    const ops = await holeOps();
    expect(ops.map((op) => op.id)).toEqual([b.id]);

    await markiereKonflikt(b.id, 'Gerät inzwischen storniert');
    const konflikt = (await holeOps()).find((op) => op.id === b.id);
    expect(konflikt?.status).toBe('conflict');
    expect(await zaehleKonflikte()).toBe(1);

    await entferneOp(b.id);
    expect(await holeOps()).toHaveLength(0);
  });

  it('spiegelt Fallback-Ops zurueck, sobald der Speicher wieder schreibbar ist', async () => {
    globalThis.indexedDB = quotaIdb();
    const a = await enqueueOp('clockin', { typ: 'kommen' });
    await warte(2);
    const b = await enqueueOp('clockin', { typ: 'gehen' });
    expect(await holeOps()).toHaveLength(2);

    // Speicher frei: frische IDB, der naechste enqueue spiegelt a+b nach.
    globalThis.indexedDB = new FakeIDBFactory() as unknown as IDBFactory;
    const c = await enqueueOp('delete', { id: 'e1', grund: 'Storno' });
    const ops = await holeOps();
    expect(ops.map((op) => op.id)).toEqual([a.id, b.id, c.id]);
    expect(ops.every((op) => op.status === 'pending')).toBe(true);
  });
});
