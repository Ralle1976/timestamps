/**
 * useSyncStatus — Offline-/Sync-Zustand für die Baustellen-PWA (MS 6).
 *
 * Bündelt IndexedDB-Outbox-Zähler, Online-/Offline-Events und den
 * Sync-Drain zu den fünf Statuswerten des SyncStatusIndicator:
 * Konflikt > Offline > Synchronisiere > Ausstehend > Synchronisiert.
 * Wird online, läuft der Drain automatisch; "syncNow" triggert manuell.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { drainOutbox } from '../offline/syncEngine';
import { zaehleKonflikte, zaehlePending } from '../offline/outbox';
import { useTimeEntryStore } from '../store/timeEntryStore';
import { toastClockDriftWarnung } from '../components/time/clockDriftToast';
import type { SyncStatus } from '../components/sync/SyncStatusIndicator';

const LAST_SYNC_KEY = 'timestamps:lastSyncAt';

interface SyncStatusState {
  status: SyncStatus;
  pendingOperations: number;
  unresolvedConflicts: number;
  lastSyncAt: string | null;
  syncNow: () => Promise<void>;
}

function leseLastSync(): string | null {
  try {
    return localStorage.getItem(LAST_SYNC_KEY);
  } catch {
    return null;
  }
}

export function useSyncStatus(): SyncStatusState {
  const [online, setOnline] = useState(() => navigator.onLine);
  const [pending, setPending] = useState(0);
  const [konflikte, setKonflikte] = useState(0);
  const [lastSyncAt, setLastSyncAt] = useState<string | null>(leseLastSync);
  const [laeuft, setLaeuft] = useState(false);
  // Guards gegen Doppel-Drain (online-Event feuert z.T. doppelt).
  const drainLaeuft = useRef(false);
  const mounted = useRef(true);

  const zaehle = useCallback(async () => {
    setPending(await zaehlePending());
    setKonflikte(await zaehleKonflikte());
  }, []);

  const syncNow = useCallback(async () => {
    if (drainLaeuft.current || !navigator.onLine) return;
    drainLaeuft.current = true;
    setLaeuft(true);
    try {
      const ergebnis = await drainOutbox();
      ergebnis.warnungen?.forEach(toastClockDriftWarnung);
      // Nachgespielte Ops sind jetzt serverseitig daheim, abgelehnte nie
      // angekommen: Seiten-Daten nachziehen, damit Liste/Statistiken und der
      // Stempel-Status nicht den Offline-Stand zeigen.
      if (ergebnis.gesendet > 0 || ergebnis.konflikte > 0) {
        const store = useTimeEntryStore.getState();
        await store.fetchTodayEntries();
        await store.setHistoryRange(store.historyVon, store.historyBis);
      }
      if (ergebnis.gesendet > 0) {
        const jetzt = new Date().toISOString();
        try {
          localStorage.setItem(LAST_SYNC_KEY, jetzt);
        } catch {
          // localStorage voll/deaktiviert: Anzeige bleibt einfach alt.
        }
        setLastSyncAt(jetzt);
        if (typeof window !== 'undefined' && typeof CustomEvent !== 'undefined') {
          window.dispatchEvent(new CustomEvent('timestamps:auftrag-synced'));
        }
      }
    } finally {
      drainLaeuft.current = false;
      if (mounted.current) {
        setLaeuft(false);
        await zaehle();
      }
    }
  }, [zaehle]);

  useEffect(() => {
    mounted.current = true;
    void zaehle();

    const onOnline = () => {
      setOnline(true);
      void syncNow();
    };
    const onOffline = () => setOnline(false);
    const onOutboxChanged = () => {
      void zaehle();
      if (navigator.onLine) {
        void syncNow();
      }
    };

    window.addEventListener('online', onOnline);
    window.addEventListener('offline', onOffline);
    window.addEventListener('timestamps:outbox-changed', onOutboxChanged);
    return () => {
      mounted.current = false;
      window.removeEventListener('online', onOnline);
      window.removeEventListener('offline', onOffline);
      window.removeEventListener('timestamps:outbox-changed', onOutboxChanged);
    };
  }, [zaehle, syncNow]);

  const status: SyncStatus = !online
    ? 'OFFLINE'
    : laeuft
      ? 'SYNCING'
      : konflikte > 0
        ? 'CONFLICTS_PENDING'
        : pending > 0
          ? 'SYNC_PENDING'
          : 'SYNCED';

  return {
    status,
    pendingOperations: pending,
    unresolvedConflicts: konflikte,
    lastSyncAt,
    syncNow,
  };
}
