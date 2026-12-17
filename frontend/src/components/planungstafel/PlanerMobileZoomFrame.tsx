/**
 * PlanerMobileZoomFrame (Mobile Planer Focus/Zoom)
 * Eigenständiger Wrapper für die Planungstafel auf Smartphones (< 768 px):
 * - Zoom-Stufen 65 % / 80 % / 100 % (plus Zwei-Finger-Pinch auf Touch-Geräten)
 * - Touch-Panning per Fingerzug im gezoomten Viewport
 * - „Kompakt-Fokus“-Umschalter zum Ausblenden von Werkzeugleiste/Dock auf 1 Klick
 * Auf Desktop/Tablet (>= 768 px) bleibt die Darstellung vollständig nativ ohne Skalierung.
 */
import React, { useCallback, useMemo, useRef, useState } from 'react';
import { Maximize2, Minimize2, Move, ZoomIn } from 'lucide-react';
import { ZoomFrameFullscreenContext } from '../common/resizableCanvasUtils';

export type PlanerZoomStufe = 65 | 80 | 100;

const ZOOM_PRESETS: readonly PlanerZoomStufe[] = [65, 80, 100];

export interface PlanerMobileZoomFrameProps {
  children: React.ReactNode;
  defaultZoom?: PlanerZoomStufe;
  compactFocus?: boolean;
  onCompactFocusChange?: (next: boolean) => void;
  className?: string;
}

function pinchDistance(touches: React.TouchList): number {
  const dx = touches[0].clientX - touches[1].clientX;
  const dy = touches[0].clientY - touches[1].clientY;
  return Math.hypot(dx, dy);
}

export const PlanerMobileZoomFrame: React.FC<PlanerMobileZoomFrameProps> = ({
  children,
  defaultZoom = 100,
  compactFocus,
  onCompactFocusChange,
  className = '',
}) => {
  const viewportRef = useRef<HTMLDivElement>(null);
  const [scale, setScale] = useState<number>(defaultZoom / 100);
  const [internalFocus, setInternalFocus] = useState(false);
  const [maximizedIds, setMaximizedIds] = useState<Set<string>>(() => new Set());

  const notifyMaximized = useCallback((id: string, active: boolean) => {
    setMaximizedIds((prev) => {
      const has = prev.has(id);
      if (active === has) return prev;
      const next = new Set(prev);
      if (active) next.add(id);
      else next.delete(id);
      return next;
    });
  }, []);

  const zoomFrameCtxValue = useMemo(
    () => ({ notifyMaximized }),
    [notifyMaximized],
  );
  const hasMaximizedCanvas = maximizedIds.size > 0;

  const isControlledFocus = typeof compactFocus === 'boolean';
  const isCompactFocus = isControlledFocus ? compactFocus : internalFocus;

  const panStateRef = useRef<{
    active: boolean;
    startX: number;
    startY: number;
    scrollLeft: number;
    scrollTop: number;
  } | null>(null);
  const pinchStateRef = useRef<{ startDist: number; startScale: number } | null>(null);

  const toggleFocus = useCallback(() => {
    const next = !isCompactFocus;
    if (!isControlledFocus) setInternalFocus(next);
    onCompactFocusChange?.(next);
  }, [isCompactFocus, isControlledFocus, onCompactFocusChange]);

  const zoomPct = Math.round(scale * 100);

  const handleTouchStart = (e: React.TouchEvent<HTMLDivElement>) => {
    const vp = viewportRef.current;
    if (!vp) return;
    if (e.touches.length === 2) {
      panStateRef.current = null;
      pinchStateRef.current = {
        startDist: pinchDistance(e.touches),
        startScale: scale,
      };
      return;
    }
    if (e.touches.length === 1 && scale < 0.99) {
      panStateRef.current = {
        active: false,
        startX: e.touches[0].clientX,
        startY: e.touches[0].clientY,
        scrollLeft: vp.scrollLeft,
        scrollTop: vp.scrollTop,
      };
    }
  };

  const handleTouchMove = (e: React.TouchEvent<HTMLDivElement>) => {
    const vp = viewportRef.current;
    if (!vp) return;
    if (e.touches.length === 2 && pinchStateRef.current) {
      const dist = pinchDistance(e.touches);
      if (pinchStateRef.current.startDist > 0) {
        const ratio = dist / pinchStateRef.current.startDist;
        const clamped = Math.max(0.65, Math.min(1, pinchStateRef.current.startScale * ratio));
        setScale(Math.round(clamped * 100) / 100);
      }
      return;
    }
    if (e.touches.length === 1 && panStateRef.current) {
      const dx = e.touches[0].clientX - panStateRef.current.startX;
      const dy = e.touches[0].clientY - panStateRef.current.startY;
      if (!panStateRef.current.active && Math.hypot(dx, dy) < 6) return;
      panStateRef.current.active = true;
      vp.scrollLeft = panStateRef.current.scrollLeft - dx;
      vp.scrollTop = panStateRef.current.scrollTop - dy;
    }
  };

  const handleTouchEnd = () => {
    panStateRef.current = null;
    pinchStateRef.current = null;
  };

  const scaledStyle: React.CSSProperties | undefined =
    !hasMaximizedCanvas && scale < 0.999
      ? {
          transform: `scale(${scale})`,
          transformOrigin: 'top left',
          width: `${(100 / scale).toFixed(2)}%`,
        }
      : undefined;

  return (
    <div
      data-testid="planer-mobile-zoom-frame"
      data-zoom={zoomPct}
      data-compact-focus={isCompactFocus ? 'true' : 'false'}
      data-fullscreen-active={hasMaximizedCanvas ? 'true' : 'false'}
      className={`space-y-2 ${className}`}
    >
      {/* Mobile-Bedienleiste (< 768 px): Zoom-Stufen & Kompakt-Fokus */}
      <div
        role="toolbar"
        aria-label="Mobile Zoom- und Fokus-Steuerung"
        data-testid="planer-mobile-zoom-bar"
        className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-ink-border bg-surface px-2.5 py-2 shadow-xs md:hidden"
      >
        <div className="flex items-center gap-1" role="group" aria-label="Zoom-Stufen">
          <span className="inline-flex items-center gap-1 pe-1 text-[11px] font-semibold text-ink-muted">
            <ZoomIn className="h-3.5 w-3.5 text-primary-ink" aria-hidden="true" />
            <span>Zoom</span>
          </span>
          {ZOOM_PRESETS.map((pct) => {
            const active = Math.abs(zoomPct - pct) <= 2;
            return (
              <button
                key={pct}
                type="button"
                aria-pressed={active}
                data-testid={`planer-zoom-${pct}`}
                onClick={() => setScale(pct / 100)}
                className={`min-h-[44px] rounded-md border px-2.5 text-xs font-semibold tabular-nums transition-colors ${
                  active
                    ? 'border-primary-600 bg-primary-600 text-primary-contrast'
                    : 'border-ink-border bg-surface-canvas text-ink hover:bg-surface-sunken'
                }`}
              >
                {pct}%
              </button>
            );
          })}
        </div>

        <div className="flex items-center gap-1.5">
          {scale < 0.999 && (
            <span
              data-testid="planer-zoom-pan-hint"
              className="inline-flex items-center gap-1 rounded bg-surface-sunken px-2 py-1 text-[11px] font-medium text-ink-muted"
            >
              <Move className="h-3 w-3" aria-hidden="true" />
              <span>Ziehen</span>
            </span>
          )}
          <button
            type="button"
            aria-pressed={isCompactFocus}
            data-testid="planer-kompakt-fokus-toggle"
            onClick={toggleFocus}
            className={`inline-flex min-h-[44px] items-center gap-1.5 rounded-md border px-3 text-xs font-semibold transition-colors ${
              isCompactFocus
                ? 'border-primary-600 bg-primary-600 text-primary-contrast'
                : 'border-ink-strong bg-surface-canvas text-ink hover:bg-surface-sunken'
            }`}
          >
            {isCompactFocus ? (
              <>
                <Maximize2 className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Fokus beenden</span>
              </>
            ) : (
              <>
                <Minimize2 className="h-3.5 w-3.5 text-primary-ink" aria-hidden="true" />
                <span>Kompakt-Fokus</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* Skalierter / Touch-Pannbarer Viewport auf schmalen Bildschirmen */}
      <div
        ref={viewportRef}
        data-testid="planer-mobile-zoom-viewport"
        onTouchStart={handleTouchStart}
        onTouchMove={handleTouchMove}
        onTouchEnd={handleTouchEnd}
        onTouchCancel={handleTouchEnd}
        className="w-full overflow-x-auto overscroll-x-contain md:overflow-visible"
      >
        <div data-testid="planer-mobile-zoom-stage" style={scaledStyle}>
          <ZoomFrameFullscreenContext.Provider value={zoomFrameCtxValue}>
            {children}
          </ZoomFrameFullscreenContext.Provider>
        </div>
      </div>
    </div>
  );
};

export default PlanerMobileZoomFrame;
