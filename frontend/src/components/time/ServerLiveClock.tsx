/**
 * ServerLiveClock Component
 * Zeigt angemeldeten Nutzern die autoritative Serverzeit inkl. Wochentag,
 * Datum und dezenter Sommer-/Winterzeit-Kennzeichnung (MESZ / MEZ) im Header.
 * Auf kompakten Displays wird ein platzsparendes Uhr-Symbol mit HH:MM + Popover gezeigt.
 */
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AlertTriangle, Clock, RefreshCw, ShieldCheck } from 'lucide-react';
import { useAuth } from '../../hooks';
import { fetchServerZeit } from '../../services';
import type { ServerZeitInfo } from '../../types';
import { cn } from '../../utils';

import {
  computeClockOffsetMs,
  formatServerClockParts,
  resolveZeitquelleStatus,
} from './serverClockUtils';

export const ServerLiveClock: React.FC = () => {
  const { isAuthenticated } = useAuth();
  const [serverInfo, setServerInfo] = useState<ServerZeitInfo | null>(null);
  const [offsetMs, setOffsetMs] = useState<number>(0);
  const [nowMs, setNowMs] = useState<number>(() => Date.now());
  const [open, setOpen] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [mobileTopPx, setMobileTopPx] = useState<number>(108);
  const wrapperRef = useRef<HTMLDivElement>(null);
  const popoverRef = useRef<HTMLDivElement>(null);

  const syncServerTime = useCallback(async () => {
    setRefreshing(true);
    try {
      const sentAt = Date.now();
      const info = await fetchServerZeit();
      const receivedAt = Date.now();
      const nextOffset = computeClockOffsetMs(info.server_utc, sentAt, receivedAt);
      if (nextOffset !== null) {
        setOffsetMs(nextOffset);
      }
      setServerInfo(info);
    } catch {
      /* Offline / Fallback auf lokale Browserzeit */
    } finally {
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    if (!isAuthenticated) return;
    void syncServerTime();
    const resyncTimer = window.setInterval(() => {
      void syncServerTime();
    }, 300_000);
    // Zeitzone/Zeitquelle in den Einstellungen gespeichert: nicht auf den Poll warten
    const onServerzeitGeaendert = () => void syncServerTime();
    window.addEventListener('timestamps:serverzeit-changed', onServerzeitGeaendert);
    return () => {
      window.clearInterval(resyncTimer);
      window.removeEventListener('timestamps:serverzeit-changed', onServerzeitGeaendert);
    };
  }, [isAuthenticated, syncServerTime]);

  useEffect(() => {
    if (!isAuthenticated) return;
    const tick = window.setInterval(() => {
      setNowMs(Date.now());
    }, 1000);
    return () => window.clearInterval(tick);
  }, [isAuthenticated]);

  const updatePopoverPosition = useCallback((): boolean => {
    const el = wrapperRef.current;
    if (!el) return false;
    const rect = el.getBoundingClientRect();
    if (rect.bottom <= 8 || rect.top >= window.innerHeight) {
      return false;
    }
    setMobileTopPx(Math.max(8, Math.round(rect.bottom + 8)));
    return true;
  }, []);

  useEffect(() => {
    if (!open) return;
    updatePopoverPosition();

    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    const onOutside = (e: MouseEvent) => {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const onScroll = (e: Event) => {
      if (e.target instanceof Node && popoverRef.current?.contains(e.target)) {
        return;
      }
      if (!updatePopoverPosition()) {
        setOpen(false);
      }
    };
    const onResize = () => {
      if (!updatePopoverPosition()) {
        setOpen(false);
      }
    };

    document.addEventListener('keydown', onKey);
    document.addEventListener('mousedown', onOutside);
    window.addEventListener('scroll', onScroll, { capture: true, passive: true });
    window.addEventListener('resize', onResize, { passive: true });
    window.addEventListener('orientationchange', onResize, { passive: true });
    return () => {
      document.removeEventListener('keydown', onKey);
      document.removeEventListener('mousedown', onOutside);
      window.removeEventListener('scroll', onScroll, true);
      window.removeEventListener('resize', onResize);
      window.removeEventListener('orientationchange', onResize);
    };
  }, [open, updatePopoverPosition]);

  const effectiveDate = useMemo(() => new Date(nowMs + offsetMs), [nowMs, offsetMs]);
  const parts = useMemo(
    () => formatServerClockParts(effectiveDate, serverInfo?.zeitzone ?? 'Europe/Berlin', serverInfo),
    [effectiveDate, serverInfo]
  );

  if (!isAuthenticated) return null;

  const clientDriftSec = Math.round(offsetMs / 1000);
  const hasNoticeableClientDrift = Math.abs(clientDriftSec) >= 60;
  const zeitquelle = resolveZeitquelleStatus(serverInfo);

  return (
    <div ref={wrapperRef} className="relative shrink-0" data-testid="server-live-clock">
      <button
        type="button"
        onClick={() => {
          if (!open) {
            updatePopoverPosition();
          }
          setOpen((prev) => !prev);
        }}
        aria-expanded={open}
        aria-label={`Serverzeit ${parts.weekdayLong}, ${parts.dateLong}, ${parts.timeHms} Uhr, ${parts.jahreszeitLabel}`}
        title={`${parts.weekdayLong}, ${parts.dateLong} · ${parts.timeHms} · ${parts.jahreszeitLabel}`}
        data-testid="server-live-clock-trigger"
        className={cn(
          'inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-border bg-surface-canvas px-2 text-xs text-ink transition-colors hover:bg-surface-sunken sm:px-2.5',
          open && 'border-primary-600 ring-1 ring-primary-600/30'
        )}
      >
        <Clock className="h-3.5 w-3.5 shrink-0 text-primary-600" aria-hidden="true" />
        {/* Smartphone: kompakt */}
        <span className="font-mono text-xs font-medium tabular-nums lg:hidden">
          {parts.timeHm}
        </span>
        {/* Desktop: Wochentag, Datum, laufende Zeit + dezenter Winter-/Sommerzeit-Badge */}
        <span className="hidden items-center gap-1.5 lg:inline-flex">
          <span className="font-medium text-ink">
            {parts.weekdayShort}, {parts.dateShort}
          </span>
          <span className="text-ink-muted">·</span>
          <span className="font-mono font-semibold tabular-nums text-ink">{parts.timeHms}</span>
          <span
            data-testid="server-clock-dst-badge"
            className="rounded border border-ink-border bg-surface-sunken px-1.5 py-0.5 text-[10px] font-medium text-ink-muted"
          >
            {parts.kuerzel} · {parts.jahreszeitKurz}
          </span>
        </span>
      </button>

      {open && (
        <div
          ref={popoverRef}
          role="dialog"
          aria-label="Serverzeit und Zeitquelle"
          data-testid="server-live-clock-popover"
          style={{
            ['--zr-clock-top' as string]: `${mobileTopPx}px`,
            ['--zr-clock-max-h' as string]: `max(140px, calc(100dvh - ${mobileTopPx + 12}px))`,
          }}
          className="fixed inset-x-3 top-[var(--zr-clock-top)] z-50 max-h-[var(--zr-clock-max-h)] overflow-y-auto overscroll-contain rounded-lg border border-ink-border bg-surface p-4 text-xs shadow-lg sm:inset-x-auto sm:right-6 sm:w-80 lg:absolute lg:inset-x-auto lg:right-0 lg:top-auto lg:mt-2 lg:max-h-[80vh] lg:w-80"
        >
          <div className="flex items-start justify-between gap-2 border-b border-ink-border pb-2.5">
            <div>
              <p className="text-[11px] font-medium uppercase tracking-wide text-ink-muted">
                Autoritative Serverzeit
              </p>
              <p className="mt-0.5 text-sm font-semibold text-ink">
                {parts.weekdayLong}, {parts.dateLong}
              </p>
              <p className="mt-0.5 font-mono text-lg font-bold tabular-nums text-primary-600">
                {parts.timeHms} Uhr
              </p>
            </div>
            <button
              type="button"
              onClick={() => void syncServerTime()}
              disabled={refreshing}
              className="inline-flex min-h-[36px] min-w-[36px] items-center justify-center rounded-md border border-ink-border bg-surface-canvas text-ink-muted hover:bg-surface-sunken hover:text-ink disabled:opacity-50"
              title="Serverzeit neu abfragen"
              aria-label="Serverzeit neu abfragen"
            >
              <RefreshCw className={cn('h-3.5 w-3.5', refreshing && 'animate-spin')} />
            </button>
          </div>

          <dl className="mt-2.5 space-y-1.5 text-ink">
            <div className="flex items-center justify-between gap-2">
              <dt className="text-ink-muted">Zeitzone</dt>
              <dd className="font-medium">{parts.zeitzone}</dd>
            </div>
            <div className="flex items-center justify-between gap-2">
              <dt className="text-ink-muted">Saison / Umstellung</dt>
              <dd className="font-medium">{parts.jahreszeitLabel}</dd>
            </div>
            <div className="flex items-start justify-between gap-2">
              <dt className="shrink-0 text-ink-muted">Zeitquelle</dt>
              <dd className="text-right font-medium">
                {zeitquelle.state === 'ok' ? (
                  <span
                    className="inline-flex items-center gap-1"
                    data-testid="server-clock-source-badge"
                    data-source-state="ok"
                  >
                    <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-success-600" aria-hidden="true" />
                    <span>{zeitquelle.label}</span>
                  </span>
                ) : zeitquelle.state === 'fallback' ? (
                  <span
                    className="inline-flex items-center gap-1 text-warning-600"
                    data-testid="server-clock-source-badge"
                    data-source-state="fallback"
                  >
                    <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-warning-600" aria-hidden="true" />
                    <span>{zeitquelle.label}</span>
                  </span>
                ) : (
                  <span data-testid="server-clock-source-badge" data-source-state="offline">
                    {zeitquelle.label}
                  </span>
                )}
              </dd>
            </div>
          </dl>

          {hasNoticeableClientDrift && (
            <p className="mt-2.5 rounded border border-warning-600/30 bg-warning-50 px-2.5 py-1.5 text-[11px] text-ink">
              Hinweis: Ihre lokale Geräteuhr weicht um{' '}
              {Math.abs(Math.round(clientDriftSec / 60))} Min. von der Serverzeit ab.
              Stempelvorgänge verwenden die verlässliche Serverzeit.
            </p>
          )}
        </div>
      )}
    </div>
  );
};
