/**
 * QuickStampDial Component — Anpassbares Schnellwahl-Kreismenue (Sternchen ★)
 *
 * Ein Tipp auf die schwebende Sternchen-Taste oeffnet die persoenlich definierten
 * Aktionen (Kommen, Pause, Auftrag wechseln, Dienstgang, Fahrt, Gehen, Kolonne,
 * Vortag nachholen) im radialen Kreisbogen in Daumen-Reichweite.
 */
import React, { useEffect, useMemo, useState } from 'react';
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
import { useAuth, useGpsStamp, useTimeEntry } from '../../hooks';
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
    colorClass: 'bg-primary-600 text-white hover:bg-primary-700',
    allowedModi: ['kommen_gehen'],
  },
  {
    id: 'pause',
    label: 'Pause starten / beenden',
    shortLabel: 'Pause',
    icon: Coffee,
    colorClass: 'bg-warning-600 text-white hover:opacity-90',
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
    colorClass: 'bg-danger-600 text-white hover:opacity-90',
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

  if (!canStampTime || isAdmin) return null;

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

  // Kreisbogen im Viertelkreis (-178° links bis -96° oben, nie ueber rechten Rand)
  const count = visibleActions.length;
  const radius = count >= 5 ? 186 : 150;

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
        className="fixed bottom-20 end-4 z-40 md:bottom-6 md:end-6"
        data-testid="quick-stamp-dial"
      >
        {/* Radial aufgespannte Schnellwahl-Symbole */}
        {open && !customizing && (
          <div className="relative" role="menu" aria-label="Schnellwahl-Aktionen">
            {visibleActions.map((act, idx) => {
              const frac = count === 1 ? 0.5 : idx / (count - 1);
              // Breiter 82°-Bogen (-178° links bis -96° oben-leicht-links), 0 Rechtscuttung
              const angleDeg = -178 + frac * 82;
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
                    'group absolute bottom-0 end-0 flex min-h-[46px] min-w-[46px] items-center justify-center rounded-full shadow-lg ring-2 ring-white transition-transform duration-150 focus:outline-none focus:ring-primary-300',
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
              style={{ transform: 'translate(-82px, -22px)' }}
              className="absolute bottom-0 end-0 flex min-h-[44px] min-w-[44px] items-center justify-center rounded-full border border-ink-strong bg-surface text-ink shadow-md hover:bg-surface-sunken"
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
          className="absolute bottom-16 end-0 w-72 rounded-xl border border-ink-strong bg-surface p-3.5 shadow-xl"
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
                    <Icon className="h-4 w-4 text-primary-700" aria-hidden="true" />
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
          'flex min-h-[54px] min-w-[54px] items-center justify-center rounded-full border-2 border-white shadow-xl transition-transform duration-150',
          open
            ? 'rotate-45 bg-ink text-surface'
            : 'bg-primary-600 text-white hover:bg-primary-700'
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
