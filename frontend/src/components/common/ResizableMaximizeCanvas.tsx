/**
 * ResizableMaximizeCanvas — Multi-Device Arbeitsflächen-Rahmen (DESIGN.md)
 *
 * Bricht Planungs-, Schicht-, Kalender- und Tabellen-Arbeitsflächen bei Bedarf
 * aus engen Seiten-Containern (`max-w-[1440px]`, `max-w-5xl`) heraus:
 * - Desktop (`>= 1024 px`): ziehbarer Höhen-Anfasser mit `localStorage`-Persistenz
 *   und `Auto-Höhe`-Zurücksetzen sowie Vollbild-Overlay via Doppelklick / Button.
 * - Tablet (`768–1023 px`) & Smartphone (`< 768 px`): fließende, unbeschnittene
 *   Höhe mit sauberem Touch-Scroll und responsivem Vollbild (`fixed inset-3 z-40`).
 */
import React, {
  useCallback,
  useContext,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
} from 'react';
import { createPortal } from 'react-dom';
import {
  ArrowLeft,
  ExternalLink,
  GripHorizontal,
  Maximize2,
  Minimize2,
  RotateCcw,
} from 'lucide-react';
import { cn } from '../../utils';
import {
  CanvasLayoutContext,
  DEFAULT_MAX_CANVAS_HEIGHT,
  DEFAULT_MIN_CANVAS_HEIGHT,
  ZoomFrameFullscreenContext,
  clampCanvasHeight,
  matchesFullscreenQuery,
  readStoredCanvasHeight,
  resolvePopoutUrl,
  writeStoredCanvasHeight,
  type CanvasLayoutState,
} from './resizableCanvasUtils';

export interface ResizableMaximizeCanvasProps {
  storageKey: string;
  title: string;
  subtitle?: string;
  className?: string;
  bodyClassName?: string;
  headerActions?: React.ReactNode;
  children: React.ReactNode;
  defaultHeight?: number;
  minHeight?: number;
  maxHeight?: number;
  resizable?: boolean;
  allowPopout?: boolean;
  isPrimary?: boolean;
  'data-testid'?: string;
}

export const ResizableMaximizeCanvas: React.FC<ResizableMaximizeCanvasProps> = ({
  storageKey,
  title,
  subtitle,
  className,
  bodyClassName,
  headerActions,
  children,
  defaultHeight,
  minHeight = DEFAULT_MIN_CANVAS_HEIGHT,
  maxHeight = DEFAULT_MAX_CANVAS_HEIGHT,
  resizable = true,
  allowPopout = true,
  isPrimary = false,
  'data-testid': dataTestId,
}) => {
  const headingId = useId();
  const instanceId = useId();
  const rootRef = useRef<HTMLDivElement>(null);
  const bodyRef = useRef<HTMLDivElement>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);
  const dragCleanupRef = useRef<(() => void) | null>(null);
  const zoomFrameCtx = useContext(ZoomFrameFullscreenContext);

  const [storedHeight, setStoredHeight] = useState<number | null>(() =>
    readStoredCanvasHeight(storageKey, minHeight, maxHeight),
  );
  const [liveDragHeight, setLiveDragHeight] = useState<number | null>(null);
  const [isMaximized, setIsMaximized] = useState<boolean>(() =>
    typeof window !== 'undefined'
      ? matchesFullscreenQuery(window.location.search, storageKey, isPrimary)
      : false,
  );

  useEffect(() => {
    setStoredHeight(readStoredCanvasHeight(storageKey, minHeight, maxHeight));
  }, [storageKey, minHeight, maxHeight]);

  const effectiveDesktopHeight = liveDragHeight ?? storedHeight ?? defaultHeight ?? null;
  const hasCustomHeight = storedHeight !== null || liveDragHeight !== null;

  const toggleMaximize = useCallback(() => {
    setIsMaximized((prev) => !prev);
  }, []);

  const closeMaximize = useCallback(() => {
    setIsMaximized(false);
  }, []);

  const resetHeight = useCallback(() => {
    setLiveDragHeight(null);
    setStoredHeight(null);
    writeStoredCanvasHeight(storageKey, null);
  }, [storageKey]);

  useEffect(() => {
    if (!zoomFrameCtx) return;
    zoomFrameCtx.notifyMaximized(instanceId, isMaximized);
    return () => {
      zoomFrameCtx.notifyMaximized(instanceId, false);
    };
  }, [zoomFrameCtx, instanceId, isMaximized]);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    window.dispatchEvent(new CustomEvent('zr:canvas-maximized', { detail: { isMaximized } }));
  }, [isMaximized]);

  // Escape schließt Vollbild nur, wenn kein darüberliegender Dialog aktiv ist.
  useEffect(() => {
    if (!isMaximized || typeof window === 'undefined') return;

    previousFocusRef.current = document.activeElement as HTMLElement | null;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';

    const rafId = window.requestAnimationFrame(() => {
      const closeBtn = rootRef.current?.querySelector<HTMLElement>('[data-canvas-close="true"]');
      closeBtn?.focus({ preventScroll: true });
    });

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key !== 'Escape' || event.defaultPrevented) return;
      const nonCanvasModals = document.querySelectorAll(
        '[role="dialog"]:not([data-canvas-id]), [aria-modal="true"]:not([data-canvas-id])',
      );
      if (nonCanvasModals.length > 0) {
        return;
      }
      const openCanvases = Array.from(
        document.querySelectorAll('[data-canvas-id][data-maximized="true"]'),
      );
      const topCanvas = openCanvases[openCanvases.length - 1];
      if (topCanvas && rootRef.current && topCanvas !== rootRef.current) {
        return;
      }
      event.preventDefault();
      closeMaximize();
    };

    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener('keydown', onKeyDown);
      document.body.style.overflow = prevOverflow;
      previousFocusRef.current?.focus?.({ preventScroll: true });
    };
  }, [isMaximized, closeMaximize]);

  useEffect(() => () => dragCleanupRef.current?.(), []);

  const startResize = useCallback(
    (event: React.PointerEvent<HTMLDivElement>) => {
      if (!resizable || isMaximized || event.button > 0) return;
      event.preventDefault();
      const startY = event.clientY;
      const currentHeight =
        liveDragHeight ??
        storedHeight ??
        defaultHeight ??
        bodyRef.current?.getBoundingClientRect().height ??
        480;

      let latestHeight = clampCanvasHeight(currentHeight, minHeight, maxHeight);
      setLiveDragHeight(latestHeight);

      const handleMove = (moveEvent: PointerEvent) => {
        latestHeight = clampCanvasHeight(
          currentHeight + (moveEvent.clientY - startY),
          minHeight,
          maxHeight,
        );
        setLiveDragHeight(latestHeight);
      };

      const finish = () => {
        window.removeEventListener('pointermove', handleMove);
        window.removeEventListener('pointerup', finish);
        window.removeEventListener('pointercancel', finish);
        dragCleanupRef.current = null;
        setLiveDragHeight(null);
        setStoredHeight(latestHeight);
        writeStoredCanvasHeight(storageKey, latestHeight);
      };

      dragCleanupRef.current?.();
      window.addEventListener('pointermove', handleMove);
      window.addEventListener('pointerup', finish);
      window.addEventListener('pointercancel', finish);
      dragCleanupRef.current = finish;
    },
    [resizable, isMaximized, liveDragHeight, storedHeight, defaultHeight, minHeight, maxHeight, storageKey],
  );

  const handleResizeKeyDown = useCallback(
    (event: React.KeyboardEvent<HTMLDivElement>) => {
      if (!resizable || isMaximized) return;
      const step = event.shiftKey ? 48 : 24;
      if (event.key !== 'ArrowUp' && event.key !== 'ArrowDown') return;
      event.preventDefault();
      const base =
        storedHeight ??
        defaultHeight ??
        bodyRef.current?.getBoundingClientRect().height ??
        480;
      const next = clampCanvasHeight(
        event.key === 'ArrowDown' ? base + step : base - step,
        minHeight,
        maxHeight,
      );
      setStoredHeight(next);
      writeStoredCanvasHeight(storageKey, next);
    },
    [resizable, isMaximized, storedHeight, defaultHeight, minHeight, maxHeight, storageKey],
  );

  const handleHeaderDoubleClick = useCallback(
    (event: React.MouseEvent<HTMLElement>) => {
      const target = event.target as HTMLElement | null;
      if (target?.closest('button, a, input, select, textarea, label')) return;
      toggleMaximize();
    },
    [toggleMaximize],
  );

  const popoutUrl = useMemo(() => resolvePopoutUrl(storageKey), [storageKey]);

  const layoutContext = useMemo<CanvasLayoutState>(
    () => ({
      isInsideCanvas: true,
      isMaximized,
      customHeightPx: storedHeight ?? liveDragHeight,
    }),
    [isMaximized, storedHeight, liveDragHeight],
  );

  const bodyStyle =
    !isMaximized && effectiveDesktopHeight !== null
      ? ({ '--zr-canvas-h': `${effectiveDesktopHeight}px` } as React.CSSProperties)
      : undefined;

  const canvasTree = (
    <>
      {isMaximized && (
        <div
          className="fixed inset-0 z-40 bg-black/75 backdrop-blur-[2px]"
          aria-hidden="true"
          onClick={closeMaximize}
        />
      )}

      <section
        ref={rootRef}
        role={isMaximized ? 'dialog' : 'region'}
        aria-modal={isMaximized || undefined}
        aria-labelledby={headingId}
        data-testid={dataTestId ?? `canvas-${storageKey}`}
        data-canvas-id={storageKey}
        data-maximized={isMaximized ? 'true' : 'false'}
        className={cn(
          'flex min-w-0 flex-col rounded-lg border border-ink-border bg-surface',
          isMaximized
            ? 'fixed inset-3 z-40 border-ink-strong shadow-sm'
            : 'relative w-full',
          className,
        )}
      >
        <header
          onDoubleClick={handleHeaderDoubleClick}
          title="Doppelklick wechselt zwischen normaler Ansicht und Vollbild"
          className={cn(
            'flex flex-wrap items-center justify-between gap-2 border-b border-ink-border bg-surface-sunken px-3 py-2 sm:px-4',
            isMaximized ? 'shrink-0 rounded-t-lg' : 'rounded-t-lg',
          )}
        >
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
              <h2 id={headingId} className="truncate text-sm font-semibold text-ink">
                {title}
              </h2>
              {subtitle && (
                <span className="truncate text-xs text-ink-muted">{subtitle}</span>
              )}
              <span className="hidden text-[11px] text-ink-muted xl:inline">
                · Doppelklick: Vollbild
              </span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {headerActions}

            {!isMaximized && resizable && hasCustomHeight && (
              <button
                type="button"
                onClick={resetHeight}
                title="Benutzerdefinierte Höhe auf Automatik zurücksetzen"
                aria-label={`${title}: Auto-Höhe`}
                data-testid={`canvas-auto-height-${storageKey}`}
                className="hidden min-h-[44px] items-center gap-1.5 rounded-md border border-ink-border bg-surface px-2.5 text-xs font-medium text-ink transition-colors duration-150 hover:bg-surface-canvas lg:inline-flex"
              >
                <RotateCcw className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span>Auto-Höhe</span>
              </button>
            )}

            {allowPopout && !isMaximized && (
              <a
                href={popoutUrl}
                target="_blank"
                rel="noopener noreferrer"
                title="Arbeitsfläche im neuen Tab im Vollbild öffnen"
                aria-label={`${title}: In neuem Tab als Vollbild öffnen`}
                data-testid={`canvas-popout-${storageKey}`}
                className="hidden min-h-[44px] min-w-[44px] items-center justify-center gap-1.5 rounded-md border border-ink-border bg-surface px-2.5 text-xs font-medium text-ink transition-colors duration-150 hover:bg-surface-canvas sm:inline-flex"
              >
                <ExternalLink className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span className="hidden xl:inline">Popout</span>
              </a>
            )}

            <button
              type="button"
              onClick={toggleMaximize}
              aria-expanded={isMaximized}
              data-canvas-close={isMaximized ? 'true' : undefined}
              data-testid={
                isMaximized
                  ? `canvas-close-${storageKey}`
                  : `canvas-maximize-${storageKey}`
              }
              aria-label={
                isMaximized
                  ? `${title}: Vollbild schließen (Escape)`
                  : `${title}: Vollbild öffnen`
              }
              className={cn(
                'inline-flex min-h-[44px] min-w-[44px] items-center justify-center gap-1.5 rounded-md border px-3 text-xs font-semibold transition-colors duration-150',
                isMaximized
                  ? 'border-ink-strong bg-ink text-surface hover:opacity-90'
                  : 'border-ink-border bg-surface text-ink hover:bg-surface-canvas',
              )}
            >
              {isMaximized ? (
                <>
                  <ArrowLeft className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>Zurück</span>
                  <Minimize2 className="hidden h-3.5 w-3.5 shrink-0 sm:inline" aria-hidden="true" />
                </>
              ) : (
                <>
                  <Maximize2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  <span className="hidden sm:inline">Vollbild</span>
                </>
              )}
            </button>
          </div>
        </header>

        <div
          ref={bodyRef}
          style={bodyStyle}
          className={cn(
            'min-w-0 p-2.5 sm:p-3',
            isMaximized
              ? 'min-h-0 flex-1 overflow-auto'
              : effectiveDesktopHeight !== null
                ? 'lg:h-[var(--zr-canvas-h)] lg:overflow-auto'
                : '',
            bodyClassName,
          )}
        >
          {children}
        </div>

        {resizable && !isMaximized && (
          <div
            role="slider"
            tabIndex={0}
            aria-label={`${title}: Höhe anpassen (Pfeiltasten auf/ab)`}
            aria-orientation="vertical"
            aria-valuemin={minHeight}
            aria-valuemax={maxHeight}
            aria-valuenow={effectiveDesktopHeight ?? minHeight}
            onPointerDown={startResize}
            onKeyDown={handleResizeKeyDown}
            data-testid={`canvas-resize-handle-${storageKey}`}
            title="Ziehen oder Pfeiltasten auf/ab, um die Höhe auf dem Desktop anzupassen"
            className="group hidden h-4 shrink-0 cursor-row-resize select-none touch-none items-center justify-between rounded-b-lg border-t border-ink-border bg-surface-sunken px-3 text-[10px] font-medium text-ink transition-colors duration-150 hover:bg-surface-canvas focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-600 lg:flex"
          >
            <span className="tabular-nums text-ink">
              {effectiveDesktopHeight !== null ? `${effectiveDesktopHeight} px` : 'Auto-Höhe'}
            </span>
            <span className="inline-flex items-center gap-1 font-medium">
              <GripHorizontal className="h-3.5 w-3.5 text-ink group-hover:text-primary-ink" aria-hidden="true" />
            </span>
            <span className="text-ink">Ziehen</span>
          </div>
        )}
      </section>
    </>
  );

  return (
    <CanvasLayoutContext.Provider value={layoutContext}>
      {isMaximized && typeof document !== 'undefined'
        ? createPortal(canvasTree, document.body)
        : canvasTree}
    </CanvasLayoutContext.Provider>
  );
};
