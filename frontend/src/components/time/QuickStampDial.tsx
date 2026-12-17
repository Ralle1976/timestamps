/**
 * QuickStampDial Component — Anpassbares Schnellwahl-Kreismenue (Sternchen ★)
 *
 * Ein Tipp auf die schwebende Sternchen-Taste oeffnet die persoenlich definierten
 * Aktionen (Kommen, Pause, Auftrag wechseln, Dienstgang, Fahrt, Gehen, Kolonne,
 * Vortag nachholen) im radialen Kreisbogen in Daumen-Reichweite.
 *
 * Geboten werden nur Stempel, die das Stempel-Gate im aktuellen Zustand annimmt
 * (#90 Stempelfolge, ArbZG §5) - siehe quickStampDialConfig.ts.
 */
import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Settings2, Star, X } from 'lucide-react';
import toast from 'react-hot-toast';
import { useAuth, useGpsStamp, useMeineZeitStatus, useModuleFlags, useTimeEntry } from '../../hooks';
import { getErrorMessage } from '../../services';
import type { TimeEntryType } from '../../types';
import { cn } from '../../utils';
import { GpsConsentModal } from './GpsConsentModal';
import { toastClockDriftWarnung } from './clockDriftToast';
import {
  ALL_ACTIONS,
  DEFAULT_ACTIONS_BY_MODUS,
  STAMP_SUCCESS_TEXT,
  dialStamp,
  ruhezeitHinweis,
  storageKey,
  visibleDialActions,
} from './quickStampDialConfig';
import type { DialActionId } from './quickStampDialConfig';
import { arcOffsets, captionBottom, gearOffset } from './quickStampDialLayout';
import { useQuickStampDialDock } from './useQuickStampDialDock';

export const QuickStampDial: React.FC = () => {
  const { user, canStampTime, isAdmin, isKolonnenführer } = useAuth();
  const { istAktiv } = useModuleFlags();
  const { currentStatus, isClockingIn, clockIn } = useTimeEntry();
  const meineStatus = useMeineZeitStatus(currentStatus, isClockingIn);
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

  const {
    side: dockSide,
    landscapeCompact: isLandscapeCompact,
    canvasMaximized,
  } = useQuickStampDialDock(sichtbar);
  useEffect(() => {
    if (!canvasMaximized) return;
    setOpen(false);
    setCustomizing(false);
  }, [canvasMaximized]);

  const availableActions = useMemo(
    () =>
      ALL_ACTIONS.filter(
        (a) => a.allowedModi.includes(effectiveModus) && (!a.kolonneOnly || isKolonnenführer)
      ),
    [effectiveModus, isKolonnenführer]
  );

  const ruhezeitAktiv = Boolean(meineStatus?.ruhezeit_aktiv);
  const visibleActions = useMemo(
    () => visibleDialActions(availableActions, selectedIds, currentStatus, ruhezeitAktiv),
    [availableActions, selectedIds, currentStatus, ruhezeitAktiv]
  );
  const ruhezeitText = ruhezeitAktiv
    ? ruhezeitHinweis(meineStatus?.ruhezeit_frei_ab, meineStatus?.arbzg_zeitzone)
    : null;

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
    const typ = dialStamp(id, currentStatus);
    if (typ) {
      await runDirectStamp(typ, STAMP_SUCCESS_TEXT[typ]);
      return;
    }
    switch (id) {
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

  // Kreisbogen um die Stern-Taste (Geometrie in quickStampDialLayout.ts)
  const punkte = arcOffsets(visibleActions.length, dockSide);
  const gear = gearOffset(dockSide);

  // Überzeile über dem Menü: sagt, warum die Ruhezeit jedes Stempeln sperrt (#94)
  const hinweis =
    open && !customizing && ruhezeitText ? (
      <p
        role="note"
        data-testid="dial-ruhezeit-hinweis"
        style={
          isLandscapeCompact
            ? undefined
            : { bottom: `calc(100% + ${captionBottom(punkte, gear)}px)` }
        }
        className={cn(
          'absolute z-10 w-max max-w-[calc(100vw-7rem)] rounded-lg border border-ink-strong bg-surface px-3 py-2 text-xs font-semibold text-ink shadow-md',
          dockSide === 'start' ? 'start-0 text-start' : 'end-0 text-end',
          isLandscapeCompact && 'bottom-full mb-2'
        )}
      >
        {ruhezeitText}
      </p>
    ) : null;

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
            className={cn(
              'absolute bottom-14 max-w-[calc(100vw-24px)]',
              dockSide === 'start' ? 'start-0' : 'end-0',
            )}
          >
            {hinweis}
            <div
              role="menu"
              aria-label="Schnellwahl-Aktionen"
              data-testid="quick-stamp-landscape-dock"
              className="flex flex-wrap items-center gap-1.5 rounded-xl border border-ink-strong bg-surface p-2 shadow-xl"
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
          </div>
        )}

        {/* Radial aufgespannte Schnellwahl-Symbole (Hochformat / Desktop) */}
        {open && !customizing && !isLandscapeCompact && (
          <div className="relative" role="menu" aria-label="Schnellwahl-Aktionen">
            {visibleActions.map((act, idx) => {
              const { x: dx, y: dy } = punkte[idx];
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
              style={{ transform: `translate(${gear.x}px, ${gear.y}px)` }}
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

      {!isLandscapeCompact && hinweis}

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
