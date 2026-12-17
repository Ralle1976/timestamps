/**
 * Pure Helper für Issue #19 (Smartphone-Kombi im Planer 2.0):
 * localStorage-Persistenz des Smartphone-Hinweises und Tageskarten-Datumslogik.
 */
export const MOBIL_HINWEIS_STORAGE_KEY = 'timestamps.planer.mobil_hinweis_aus';

interface StorageLike {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
}

function getSafeStorage(storage?: StorageLike | null): StorageLike | null {
  if (storage !== undefined) return storage;
  if (typeof window === 'undefined') return null;
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

export function istMobileHinweisUnterdrueckt(storage?: StorageLike | null): boolean {
  const store = getSafeStorage(storage);
  if (!store) return false;
  try {
    return store.getItem(MOBIL_HINWEIS_STORAGE_KEY) === '1';
  } catch {
    return false;
  }
}

export function speichereMobileHinweisUnterdrueckt(
  unterdruecken: boolean,
  storage?: StorageLike | null,
): void {
  if (!unterdruecken) return;
  const store = getSafeStorage(storage);
  if (!store) return;
  try {
    store.setItem(MOBIL_HINWEIS_STORAGE_KEY, '1');
  } catch {
    // Storage blockiert — Sitzungs-Dismiss bleibt aktiv
  }
}

const WOCHENTAG_KURZ = ['So', 'Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa'] as const;

export function formatTagTitel(isoDatum: string): string {
  const parts = isoDatum.split('-').map(Number);
  if (parts.length !== 3 || parts.some(Number.isNaN)) return isoDatum;
  const dt = new Date(Date.UTC(parts[0], parts[1] - 1, parts[2]));
  const wt = WOCHENTAG_KURZ[dt.getUTCDay()] ?? '';
  const d = String(parts[2]).padStart(2, '0');
  const m = String(parts[1]).padStart(2, '0');
  return `${wt}, ${d}.${m}.${parts[0]}`;
}

export function waehleStartTag(tage: string[], heuteIso: string): string {
  if (tage.includes(heuteIso)) return heuteIso;
  return tage[0] ?? heuteIso;
}
