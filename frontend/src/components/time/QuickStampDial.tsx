/**
 * QuickStampDial Component — Anpassbares Schnellwahl-Kreismenue (Sternchen ★)
 *
 * Ein Tipp auf die schwebende Sternchen-Taste oeffnet die persoenlich definierten
 * Aktionen (Kommen, Pause, Auftrag wechseln, Dienstgang, Fahrt, Gehen, Kolonne,
 * Vortag nachholen) im radialen Kreisbogen in Daumen-Reichweite.
 */
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Briefcase,
  Coffee,
  History,
  LogIn,
  LogOut,
  MapPin,
  Navigation,
  Settings2,
  Star,
  Users,
  X,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { useAuth, useGpsStamp, useModuleFlags, useTimeEntry } from '../../hooks';
import { getErrorMessage } from '../../services';
import type { TimeEntryType } from '../../types';
import { cn } from '../../utils';
import { GpsConsentModal } from './GpsConsentModal';
import { toastClockDriftWarnung } from './clockDriftToast';

export type DialActionId =
  | 'kommen'
  | 'pause'
  | 'auftrag'
  | 'dienstgang'
  | 'fahrt'
  | 'gehen'
  | 'vortag'
  | 'kolonne';

interface DialActionDef {
  id: DialActionId;
  label: string;
  shortLabel: string;
  icon: React.ComponentType<{ className?: string }>;
  colorClass: string;
  kolonneOnly?: boolean;
  allowedModi: ('kommen_gehen' | 'auftragsbezogen' | 'kolonne' | 'multikolonne')[];
}

const ALL_ACTIONS: DialActionDef[] = [
  {
    id: 'kommen',
    label: 'Arbeit starten (Kommen)',
    shortLabel: 'Kommen',
    icon: LogIn,
    colorClass: 'bg-primary-600 text-primary-contrast hover:bg-primary-700',
    allowedModi: ['kommen_gehen'],
  },
  {
    id: 'pause',
    label: 'Pause starten / beenden',
    shortLabel: 'Pause',
    icon: Coffee,
    colorClass: 'bg-warning-600 text-[var(--zr-warning-contrast)] hover:opacity-90',
    allowedModi: ['kommen_gehen'],
  },
  {
    id: 'auftrag',
    label: 'Auftrag wählen / Umstempeln',
    shortLabel: 'Auftrag',
    icon: Briefcase,
    colorClass: 'bg-sky-700 text-white hover:bg-sky-800',
    allowedModi: ['auftragsbezogen', 'kolonne', 'multikolonne'],
  },
  {
    id: 'dienstgang',
    label: 'Dienstgang stempeln',
    shortLabel: 'Dienstgang',
    icon: Navigation,
    colorClass: 'bg-emerald-700 text-white hover:bg-emerald-800',
    allowedModi: ['kommen_gehen'],
  },
  {
    id: 'fahrt',
    label: 'Fahrt / Außendienst',
    shortLabel: 'Fahrt',
    icon: MapPin,
    colorClass: 'bg-indigo-700 text-white hover:bg-indigo-800',
    allowedModi: ['auftragsbezogen', 'kolonne', 'multikolonne'],
  },
  {
    id: 'gehen',
    label: 'Feierabend (Gehen)',
    shortLabel: 'Feierabend',
    icon: LogOut,
    colorClass: 'bg-danger-600 text-[var(--zr-danger-contrast)] hover:opacity-90',
    allowedModi: ['kommen_gehen'],
  },
  {
    id: 'vortag',
    label: 'Vortag nachholen',
    shortLabel: 'Vortag',
    icon: History,
    colorClass: 'bg-amber-700 text-white hover:bg-amber-800',
    allowedModi: ['kommen_gehen', 'auftragsbezogen', 'kolonne', 'multikolonne'],
  },
  {
    id: 'kolonne',
    label: 'Kolonne stempeln',
    shortLabel: 'Kolonne',
    icon: Users,
    colorClass: 'bg-slate-800 text-white hover:bg-slate-900',
    kolonneOnly: true,
    allowedModi: ['kolonne', 'multikolonne'],
  },
];

const DEFAULT_ACTIONS_BY_MODUS: Record<string, DialActionId[]> = {
  kommen_gehen: ['kommen', 'pause', 'dienstgang', 'gehen', 'vortag'],
  auftragsbezogen: ['auftrag', 'fahrt', 'vortag'],
  kolonne: ['auftrag', 'fahrt', 'kolonne', 'vortag'],
  multikolonne: ['auftrag', 'fahrt', 'kolonne', 'vortag'],
};

function storageKey(userId?: string): string {
  return `timestamps_quick_dial_${userId ?? 'anon'}_v1`;
}

export const QuickStampDial: React.FC = () => {
  const { user, canStampTime, isAdmin, isKolonnenführer } = useAuth();
  const { istAktiv } = useModuleFlags();
  const { currentStatus, isClockingIn, clockIn } = useTimeEntry();
  const {
    policy,
    platform,
    promptOpen,
    resolveGpsCapture,
    confirmAllow,
    confirmSkip,
    cancelPrompt,
  } = useGpsStamp();
  const navigate = useNavigate();

  const [open, setOpen] = useState(false);
  const [customizing, setCustomizing] = useState(false);
  const [dockSide, setDockSide] = useState<'end' | 'start'>('end');
  const [isLandscapeCompact, setIsLandscapeCompact] = useState(false);
  const [canvasMaximized, setCanvasMaximized] = useState(false);
  const rafRef = useRef<number | null>(null);
  const effectiveModus = user?.erfassungsmodus ?? (isKolonnenführer ? 'kolonne' : 'kommen_gehen');
  const [selectedIds, setSelectedIds] = useState<DialActionId[]>(() => {
    const defaults = DEFAULT_ACTIONS_BY_MODUS[effectiveModus] ?? DEFAULT_ACTIONS_BY_MODUS.kommen_gehen;
    if (typeof window === 'undefined') return defaults;
    try {
      const raw = window.localStorage.getItem(storageKey(user?.id));
      if (raw) {
        const parsed = JSON.parse(raw) as DialActionId[];
        if (Array.isArray(parsed) && parsed.length > 0) return parsed.slice(0, 6);
      }
    } catch {
      // ignore storage errors
    }
    return defaults;
  });

  useEffect(() => {
    if (typeof window === 'undefined') return;
    try {
      window.localStorage.setItem(storageKey(user?.id), JSON.stringify(selectedIds));
    } catch {
      // ignore
    }
  }, [selectedIds, user?.id]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setOpen(false);
        setCustomizing(false);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open]);

  const stempeluhrAktiv = istAktiv('stempeluhr');
  const sichtbar = canStampTime && !isAdmin && stempeluhrAktiv;

  const evaluatePosition = useCallback(() => {
    if (typeof window === 'undefined' || typeof document === 'undefined') return;
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const landscapeCompact = vh <= 500;
    setIsLandscapeCompact(landscapeCompact);

    const maxCanvasOpen = Boolean(
      document.querySelector('[data-canvas-id][data-maximized="true"]'),
    );
    setCanvasMaximized(maxCanvasOpen);
    if (maxCanvasOpen) {
      setOpen(false);
      setCustomizing(false);
      return;
    }

    const size = landscapeCompact ? 44 : vw >= 640 ? 54 : 48;
    const bottomGap = landscapeCompact ? (vw >= 768 ? 12 : 56) : vw >= 768 ? 24 : 80;
    const sideGap = landscapeCompact ? 12 : vw >= 768 ? 24 : 16;

    const endRect = {
      left: vw - sideGap - size,
      right: vw - sideGap,
      top: vh - bottomGap - size,
      bottom: vh - bottomGap,
    };
    const startRect = {
      left: sideGap,
      right: sideGap + size,
      top: vh - bottomGap - size,
      bottom: vh - bottomGap,
    };

    const targets = document.querySelectorAll<HTMLElement>(
      'main button, main a[href], main [role="button"], main input, main select',
    );
    const pad = 6;
    let endHits = 0;
    let startHits = 0;
    for (const el of targets) {
      const r = el.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      if (r.bottom < 0 || r.top > vh || r.right < 0 || r.left > vw) continue;
      if (
        !(
          endRect.right + pad < r.left ||
          endRect.left - pad > r.right ||
          endRect.bottom + pad < r.top ||
          endRect.top - pad > r.bottom
        )
      ) {
        endHits += 1;
      }
      if (
        !(
          startRect.right + pad < r.left ||
          startRect.left - pad > r.right ||
          startRect.bottom + pad < r.top ||
          startRect.top - pad > r.bottom
        )
      ) {
        startHits += 1;
      }
    }
    setDockSide(endHits > 0 && startHits < endHits ? 'start' : 'end');
  }, []);

  useEffect(() => {
    if (!sichtbar || typeof window === 'undefined') return;
    const scheduleEval = () => {
      if (rafRef.current !== null) return;
      rafRef.current = window.requestAnimationFrame(() => {
        rafRef.current = null;
        evaluatePosition();
      });
    };

    evaluatePosition();
    window.addEventListener('resize', scheduleEval);
    window.addEventListener('scroll', scheduleEval, true);
    window.addEventListener('zr:canvas-maximized', scheduleEval);
    const mainEl = document.querySelector('main');
    const observer =
      typeof MutationObserver !== 'undefined' && mainEl
        ? new MutationObserver(scheduleEval)
        : null;
    observer?.observe(mainEl!, { childList: true, subtree: true, attributes: true });

    return () => {
      if (rafRef.current !== null) {
        window.cancelAnimationFrame(rafRef.current);
        rafRef.current = null;
      }
      window.removeEventListener('resize', scheduleEval);
      window.removeEventListener('scroll', scheduleEval, true);
      window.removeEventListener('zr:canvas-maximized', scheduleEval);
      observer?.disconnect();
    };
  }, [sichtbar, evaluatePosition]);

  const availableActions = useMemo(
    () =>
      ALL_ACTIONS.filter(
        (a) => a.allowedModi.includes(effectiveModus) && (!a.kolonneOnly || isKolonnenführer)
      ),
    [effectiveModus, isKolonnenführer]
  );

  const visibleActions = useMemo(() => {
    const filtered = availableActions.filter((a) => selectedIds.includes(a.id)).slice(0, 6);
    return filtered.length > 0 ? filtered : availableActions.slice(0, 6);
  }, [availableActions, selectedIds]);

  if (!sichtbar || canvasMaximized) return null;

  const toggleAction = (id: DialActionId) => {
    setSelectedIds((prev) => {
      if (prev.includes(id)) {
        return prev.length > 1 ? prev.filter((x) => x !== id) : prev;
      }
      if (prev.length >= 6) {
        toast('Maximal 6 Schnellwahl-Symbole auf dem Kreis.');
        return prev;
      }
      return [...prev, id];
    });
  };

  const runDirectStamp = async (typ: TimeEntryType, msg: string) => {
    try {
      const gpsFields = await resolveGpsCapture('Schnellwahl-Sternchen');
      const response = await clockIn({ typ, ...gpsFields });
      toast.success(msg);
      toastClockDriftWarnung(response?.clock_drift_warnung);
      setOpen(false);
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };

  const handleAction = async (id: DialActionId) => {
    switch (id) {
      case 'kommen':
        await runDirectStamp('kommen', 'Eingestempelt — Arbeitszeit läuft');
        break;
      case 'pause':
        if (currentStatus === 'on_break') {
          await runDirectStamp('pause_ende', 'Pause beendet — Arbeitszeit läuft weiter');
        } else {
          await runDirectStamp('pause_start', 'Pause gestartet');
        }
        break;
      case 'dienstgang':
        await runDirectStamp('dienstgang', 'Dienstgang erfasst');
        break;
      case 'gehen':
        await runDirectStamp('gehen', 'Ausgestempelt — Feierabend erfasst');
        break;
      case 'auftrag':
      case 'fahrt':
        setOpen(false);
        navigate('/dashboard?modus=auftrag');
        break;
      case 'vortag':
        setOpen(false);
        navigate('/antraege?tab=zeit');
        break;
      case 'kolonne':
        setOpen(false);
        navigate('/teams');
        break;
    }
  };

  // Kreisbogen im Viertelkreis (-178° links bis -96° oben bzw. gespiegelt bei dockSide='start')
  const count = visibleActions.length;
  const radius = count >= 5 ? 186 : 150;
  const dockPositionClass = isLandscapeCompact
    ? dockSide === 'start'
      ? 'bottom-14 start-3 md:bottom-3 md:start-3'
      : 'bottom-14 end-3 md:bottom-3 md:end-3'
    : dockSide === 'start'
      ? 'bottom-20 start-4 md:bottom-6 md:start-6'
      : 'bottom-20 end-4 md:bottom-6 md:end-6';

  return (
    <>
      {open && !customizing && (
        <div
          aria-hidden="true"
          onClick={() => setOpen(false)}
          className="fixed inset-0 z-30 bg-black/20"
        />
      )}
      <div
        className={cn('fixed', open || customizing ? 'z-40' : 'z-30', dockPositionClass)}
        data-testid="quick-stamp-dial"
        data-dock-side={dockSide}
        data-landscape-compact={isLandscapeCompact ? 'true' : 'false'}
      >
        {/* Kompaktes Querformat-Dock bei sehr kleiner Viewport-Höhe (<= 500px) */}
        {open && !customizing && isLandscapeCompact && (
          <div
            role="menu"
            aria-label="Schnellwahl-Aktionen"
            data-testid="quick-stamp-landscape-dock"
            className={cn(
              'absolute bottom-14 flex max-w-[calc(100vw-24px)] flex-wrap items-center gap-1.5 rounded-xl border border-ink-strong bg-surface p-2 shadow-xl',
              dockSide === 'start' ? 'start-0' : 'end-0',
            )}
          >
            {visibleActions.map((act) => {
              const Icon = act.icon;
              const dynamicLabel =
                act.id === 'pause' && currentStatus === 'on_break'
                  ? 'Pause Ende'
                  : act.shortLabel;
              return (
                <button
                  key={act.id}
                  type="button"
                  role="menuitem"
                  disabled={isClockingIn}
                  onClick={() => void handleAction(act.id)}
                  data-testid={`dial-action-${act.id}`}
                  title={act.label}
                  aria-label={act.label}
                  className={cn(
                    'inline-flex min-h-[44px] items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold shadow-sm',
                    act.colorClass,
                  )}
                >
                  <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{dynamicLabel}</span>
                </button>
              );
            })}
            <button
              type="button"
              onClick={() => setCustomizing(true)}
              data-testid="dial-customize-btn"
              aria-label="Schnellwahl anpassen"
              title="Eigene Schnellwahl-Tasten wählen"
              className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-lg border border-ink-strong bg-surface text-ink hover:bg-surface-sunken"
            >
              <Settings2 className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        )}

        {/* Radial aufgespannte Schnellwahl-Symbole (Hochformat / Desktop) */}
        {open && !customizing && !isLandscapeCompact && (
          <div className="relative" role="menu" aria-label="Schnellwahl-Aktionen">
            {visibleActions.map((act, idx) => {
              const frac = count === 1 ? 0.5 : idx / (count - 1);
              // Breiter 82°-Bogen (-178°..-96° rechts unten, -84°..-2° links unten)
              const angleDeg = dockSide === 'start' ? -84 + frac * 82 : -178 + frac * 82;
              const rad = (angleDeg * Math.PI) / 180;
              const dx = Math.round(Math.cos(rad) * radius);
              const dy = Math.round(Math.sin(rad) * radius);
              const Icon = act.icon;
              const dynamicLabel =
                act.id === 'pause' && currentStatus === 'on_break'
                  ? 'Pause Ende'
                  : act.shortLabel;

              return (
                <button
                  key={act.id}
                  type="button"
                  role="menuitem"
                  disabled={isClockingIn}
                  onClick={() => void handleAction(act.id)}
                  data-testid={`dial-action-${act.id}`}
                  style={{ transform: `translate(${dx}px, ${dy}px)` }}
                  title={act.label}
                  aria-label={act.label}
                  className={cn(
                    'group absolute bottom-0 flex min-h-[46px] min-w-[46px] items-center justify-center rounded-full shadow-lg ring-2 ring-white transition-transform duration-150 focus:outline-none focus:ring-primary-300',
                    dockSide === 'start' ? 'start-0' : 'end-0',
                    act.colorClass
                  )}
                >
                  <Icon className="h-5 w-5" aria-hidden="true" />
                  <span className="pointer-events-none absolute -bottom-5 whitespace-nowrap rounded bg-ink px-1.5 py-0.5 text-[10px] font-semibold leading-none text-surface shadow">
                    {dynamicLabel}
                  </span>
                </button>
              );
            })}

            {/* Zahnrad zum freien Konfigurieren der Kreis-Aktionen (im Innenbogen) */}
            <button
              type="button"
              onClick={() => setCustomizing(true)}
              data-testid="dial-customize-btn"
              aria-label="Schnellwahl anpassen"
              title="Eigene Schnellwahl-Tasten wählen"
              style={{
                transform: dockSide === 'start' ? 'translate(82px, -22px)' : 'translate(-82px, -22px)',
              }}
              className={cn(
                'absolute bottom-0 flex min-h-[44px] min-w-[44px] items-center justify-center rounded-full border border-ink-strong bg-surface text-ink shadow-md hover:bg-surface-sunken',
                dockSide === 'start' ? 'start-0' : 'end-0',
              )}
            >
              <Settings2 className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        )}

      {/* Anpassungs-Popover */}
      {customizing && (
        <div
          role="dialog"
          aria-label="Schnellwahl anpassen"
          data-testid="dial-customize-panel"
          className={cn(
            'absolute bottom-16 w-72 rounded-xl border border-ink-strong bg-surface p-3.5 shadow-xl',
            dockSide === 'start' ? 'start-0' : 'end-0',
          )}
        >
          <div className="mb-2 flex items-center justify-between">
            <span className="text-xs font-bold text-ink">
              Schnellwahl-Kreis (max. 6)
            </span>
            <button
              type="button"
              onClick={() => setCustomizing(false)}
              aria-label="Anpassung schließen"
              className="inline-flex min-h-[36px] min-w-[36px] items-center justify-center rounded text-ink-muted hover:bg-surface-sunken"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
          <div className="space-y-1.5">
            {availableActions.map((act) => {
              const Icon = act.icon;
              const checked = selectedIds.includes(act.id);
              return (
                <label
                  key={act.id}
                  className="flex min-h-[40px] cursor-pointer items-center justify-between rounded-md border border-ink-border px-2.5 py-1 text-xs hover:bg-surface-sunken"
                >
                  <span className="flex items-center gap-2 font-medium text-ink">
                    <Icon className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                    {act.label}
                  </span>
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleAction(act.id)}
                    className="h-4 w-4 rounded"
                  />
                </label>
              );
            })}
          </div>
        </div>
      )}

      {/* Sternchen-Hauptbutton */}
      <button
        type="button"
        onClick={() => {
          setCustomizing(false);
          setOpen((v) => !v);
        }}
        data-testid="quick-stamp-dial-trigger"
        aria-expanded={open}
        aria-label={open ? 'Schnellwahl schließen' : 'Schnellwahl-Sternchen öffnen'}
        title="Schnellwahl (★) — Stempel-Aktionen im Kreis"
        className={cn(
          'flex items-center justify-center rounded-full border-2 border-white shadow-xl transition-transform duration-150',
          isLandscapeCompact ? 'min-h-[44px] min-w-[44px]' : 'min-h-[48px] min-w-[48px] sm:min-h-[54px] sm:min-w-[54px]',
          open
            ? 'rotate-45 bg-ink text-surface'
            : 'bg-primary-600 text-primary-contrast hover:bg-primary-700'
        )}
      >
        {open ? <X className="h-6 w-6" aria-hidden="true" /> : <Star className="h-6 w-6 fill-current" aria-hidden="true" />}
      </button>

      <GpsConsentModal
        isOpen={promptOpen}
        platform={platform}
        modus={policy?.gps_modus ?? 'optional'}
        onAllow={confirmAllow}
        onSkip={confirmSkip}
        onCancel={cancelPrompt}
      />
      </div>
    </>
  );
};
