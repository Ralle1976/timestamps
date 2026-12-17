/**
 * Reine Hilfsfunktionen, Konstanten und Layout-Kontext für `<ResizableMaximizeCanvas>`.
 * Ausgelagert aus der `.tsx`-Komponente für sauberes Fast Refresh ohne ESLint-Warnungen.
 */
import { createContext, useContext } from 'react';

const STORAGE_PREFIX = 'timestamps.canvas.height.';
export const DEFAULT_MIN_CANVAS_HEIGHT = 280;
export const DEFAULT_MAX_CANVAS_HEIGHT = 1400;

export interface CanvasLayoutState {
  isInsideCanvas: boolean;
  isMaximized: boolean;
  customHeightPx: number | null;
}

export const CanvasLayoutContext = createContext<CanvasLayoutState>({
  isInsideCanvas: false,
  isMaximized: false,
  customHeightPx: null,
});

export interface ZoomFrameFullscreenContextValue {
  notifyMaximized: (id: string, active: boolean) => void;
}

export const ZoomFrameFullscreenContext = createContext<ZoomFrameFullscreenContextValue | null>(null);

export function useCanvasLayout(): CanvasLayoutState {
  return useContext(CanvasLayoutContext);
}

export function clampCanvasHeight(
  value: number,
  minHeight = DEFAULT_MIN_CANVAS_HEIGHT,
  maxHeight = DEFAULT_MAX_CANVAS_HEIGHT,
): number {
  if (!Number.isFinite(value)) return minHeight;
  return Math.round(Math.min(maxHeight, Math.max(minHeight, value)));
}

export function canvasStorageItemKey(storageKey: string): string {
  return `${STORAGE_PREFIX}${storageKey}`;
}

export function readStoredCanvasHeight(
  storageKey: string,
  minHeight = DEFAULT_MIN_CANVAS_HEIGHT,
  maxHeight = DEFAULT_MAX_CANVAS_HEIGHT,
): number | null {
  if (typeof window === 'undefined') return null;
  try {
    const raw = window.localStorage.getItem(canvasStorageItemKey(storageKey));
    if (!raw) return null;
    const parsed = Number(raw);
    if (!Number.isFinite(parsed) || parsed <= 0) return null;
    return clampCanvasHeight(parsed, minHeight, maxHeight);
  } catch {
    return null;
  }
}

export function writeStoredCanvasHeight(storageKey: string, heightPx: number | null): void {
  if (typeof window === 'undefined') return;
  try {
    const key = canvasStorageItemKey(storageKey);
    if (heightPx === null) {
      window.localStorage.removeItem(key);
    } else {
      window.localStorage.setItem(key, String(Math.round(heightPx)));
    }
  } catch {
    // Gesperrter Speicher (z. B. Privacy-Modus) darf die Arbeitsfläche nie blockieren.
  }
}

export function matchesFullscreenQuery(
  search: string,
  storageKey: string,
  isPrimary = false,
): boolean {
  if (!search) return false;
  const params = new URLSearchParams(search.startsWith('?') ? search.slice(1) : search);
  if (params.get('fullscreen') !== '1') return false;
  const targetCanvas = params.get('canvas');
  if (targetCanvas) return targetCanvas === storageKey;
  return Boolean(isPrimary);
}

export function resolvePopoutUrl(storageKey: string, href?: string): string {
  const fallback = `?fullscreen=1&canvas=${encodeURIComponent(storageKey)}`;
  const raw = href ?? (typeof window !== 'undefined' ? window.location.href : '');
  if (!raw) return fallback;
  try {
    const url = new URL(raw, 'http://localhost');
    url.searchParams.set('fullscreen', '1');
    url.searchParams.set('canvas', storageKey);
    return `${url.pathname}${url.search}${url.hash}`;
  } catch {
    return fallback;
  }
}
