/**
 * Outbox — IndexedDB-Queue für Offline-Aktionen (MS 6 Baustellen-PWA).
 *
 * Stempeln/Notiz/Storno ohne Netz landen hier statt im Nirgendwo; der
 * Sync-Engine (syncEngine.ts) spielt sie FIFO nach, sobald wieder online.
 * Konflikt-Operationen (403/409/422 beim Nachspielen) bleiben sichtbar und
 * blockieren die Queue nicht — Daten werden nie still verworfen.
 *
 * Quota-Schutz (Wave 6): meldet IndexedDB einen vollen Gerätespeicher
 * (QuotaExceededError / NS_ERROR_DOM_QUOTA_REACHED / code 22), landen Ops
 * in einer In-Memory-Fallback-Queue statt still verloren zu gehen. Die UI
 * hört auf 'timestamps:outbox-quota' (detail.behoben) und zeigt das
 * Recovery-Banner an; sobald der Speicher wieder schreibbar ist, spiegelt
 * der nächste enqueue die Fallback-Ops zurück nach IndexedDB.
 */

export type OutboxTyp =
  | 'clockin'
  | 'update_notiz'
  | 'delete'
  | 'auftrag_start'
  | 'auftrag_stop'
  | 'auftrag_umstempeln';

function notifyOutboxChanged(): void {
  if (typeof window !== 'undefined' && typeof CustomEvent !== 'undefined') {
    window.dispatchEvent(new CustomEvent('timestamps:outbox-changed'));
  }
}
export type OutboxStatus = 'pending' | 'conflict';

export interface OutboxOp {
  id: string;
  typ: OutboxTyp;
  /** Originale Aufruf-Argumente (z. B. ClockInRequest bzw. {id, notiz|grund}). */
  payload: Record<string, unknown>;
  createdAt: string;
  status: OutboxStatus;
  /** Konflikt-Grund vom Backend (403/409/422), nur bei status='conflict'. */
  meldung?: string;
}

const DB_NAME = 'timestamps-offline';
const DB_VERSION = 1;
const STORE = 'outbox';

const fallbackQueue: OutboxOp[] = [];

function istQuotaFehler(error: unknown): boolean {
  const e = error as { name?: string; code?: number } | null;
  return (
    !!e &&
    (e.name === 'QuotaExceededError' || e.name === 'NS_ERROR_DOM_QUOTA_REACHED' || e.code === 22)
  );
}

function benachrichtigeQuota(behoben: boolean): void {
  if (typeof window !== 'undefined' && typeof CustomEvent !== 'undefined') {
    window.dispatchEvent(new CustomEvent('timestamps:outbox-quota', { detail: { behoben } }));
  }
}

/** Fallback-Ops FIFO nachträglich in IndexedDB sichern (put = idempotent). */
async function spiegeleFallback(): Promise<void> {
  for (const op of [...fallbackQueue]) {
    await mitStore('readwrite', (store) => store.put(op));
    const idx = fallbackQueue.indexOf(op);
    if (idx >= 0) fallbackQueue.splice(idx, 1);
  }
  if (!fallbackQueue.length) {
    benachrichtigeQuota(true);
    notifyOutboxChanged();
  }
}

function neueId(): string {
  return typeof crypto !== 'undefined' && 'randomUUID' in crypto
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random()}`;
}

function openOutbox(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {
      if (!request.result.objectStoreNames.contains(STORE)) {
        request.result.createObjectStore(STORE, { keyPath: 'id' });
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error ?? new Error('IndexedDB-Fehler'));
  });
}

async function mitStore<T>(modus: IDBTransactionMode, fn: (store: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const db = await openOutbox();
  return new Promise<T>((resolve, reject) => {
    const tx = db.transaction(STORE, modus);
    const request = fn(tx.objectStore(STORE));
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error ?? new Error('IndexedDB-Fehler'));
    tx.oncomplete = () => db.close();
  });
}

/** Aktion in die Queue stellen (FIFO über createdAt). */
export async function enqueueOp(typ: OutboxTyp, payload: Record<string, unknown>): Promise<OutboxOp> {
  const op: OutboxOp = {
    id: neueId(),
    typ,
    payload,
    createdAt: new Date().toISOString(),
    status: 'pending',
  };
  try {
    await mitStore('readwrite', (store) => store.add(op));
  } catch (error) {
    if (!istQuotaFehler(error)) throw error;
    // Gerätespeicher voll: Op wandert in den Arbeitsspeicher, nichts geht verloren.
    fallbackQueue.push(op);
    benachrichtigeQuota(false);
    return op;
  }
  try {
    // Ist der Speicher wieder schreibbar, holen wir versäumte Ops nach.
    await spiegeleFallback();
  } catch {
    // Weiterhin voll: Ops bleiben im Fallback, Banner bleibt sichtbar.
  }
  notifyOutboxChanged();
  return op;
}

/** Alle Ops, älteste zuerst (Reihenfolge für den Drain). */
export async function holeOps(): Promise<OutboxOp[]> {
  let ops: OutboxOp[] = [];
  try {
    ops = await mitStore<OutboxOp[]>('readonly', (store) => store.getAll());
  } catch (error) {
    if (!istQuotaFehler(error)) throw error;
  }
  return [...ops, ...fallbackQueue].sort((a, b) => a.createdAt.localeCompare(b.createdAt));
}

export async function zaehlePending(): Promise<number> {
  const ops = await holeOps();
  return ops.filter((op) => op.status === 'pending').length;
}

export async function zaehleKonflikte(): Promise<number> {
  const ops = await holeOps();
  return ops.filter((op) => op.status === 'conflict').length;
}

/** 403/409/422 beim Nachspielen: Op als Konflikt markieren, nicht löschen. */
export async function markiereKonflikt(id: string, meldung: string): Promise<void> {
  const fb = fallbackQueue.find((op) => op.id === id);
  if (fb) {
    fallbackQueue[fallbackQueue.indexOf(fb)] = { ...fb, status: 'conflict', meldung };
    notifyOutboxChanged();
    return;
  }
  const op = await mitStore<OutboxOp | undefined>('readonly', (store) => store.get(id));
  if (!op) return;
  await mitStore('readwrite', (store) => store.put({ ...op, status: 'conflict', meldung }));
  notifyOutboxChanged();
}

/** Nach erfolgreichen Nachspielen aus der Queue nehmen. */
export async function entferneOp(id: string): Promise<void> {
  const fbIdx = fallbackQueue.findIndex((op) => op.id === id);
  if (fbIdx >= 0) {
    fallbackQueue.splice(fbIdx, 1);
  } else {
    await mitStore('readwrite', (store) => store.delete(id));
  }
  notifyOutboxChanged();
}

/** Konflikt-Op nach Nutzer-Entscheidung verwerfen (nur explizit, nie automatisch). */
export async function verwerfeOp(id: string): Promise<void> {
  await entferneOp(id);
}
