/**
 * Actions and stamp-gate logic of the quick-select dial (QuickStampDial).
 * Pure data and functions, so the gate can be tested without rendering.
 */
import type { ComponentType } from 'react';
import {
  Briefcase,
  Coffee,
  History,
  LogIn,
  LogOut,
  MapPin,
  Navigation,
  Users,
} from 'lucide-react';
import type { TimeEntryType } from '../../types';
import type { ClockStatus } from '../../utils';

export type DialActionId =
  | 'kommen'
  | 'pause'
  | 'auftrag'
  | 'dienstgang'
  | 'fahrt'
  | 'gehen'
  | 'vortag'
  | 'kolonne';

export interface DialActionDef {
  id: DialActionId;
  label: string;
  shortLabel: string;
  icon: ComponentType<{ className?: string }>;
  colorClass: string;
  kolonneOnly?: boolean;
  allowedModi: ('kommen_gehen' | 'auftragsbezogen' | 'kolonne' | 'multikolonne')[];
}

export const ALL_ACTIONS: DialActionDef[] = [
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

export const DEFAULT_ACTIONS_BY_MODUS: Record<string, DialActionId[]> = {
  kommen_gehen: ['kommen', 'pause', 'dienstgang', 'gehen', 'vortag'],
  auftragsbezogen: ['auftrag', 'fahrt', 'vortag'],
  kolonne: ['auftrag', 'fahrt', 'kolonne', 'vortag'],
  multikolonne: ['auftrag', 'fahrt', 'kolonne', 'vortag'],
};

export function storageKey(userId?: string): string {
  return `timestamps_quick_dial_${userId ?? 'anon'}_v1`;
}

/** Stamp the action sends in the given status; null for navigation-only actions. */
export function dialStamp(
  id: DialActionId,
  status: ClockStatus | null | undefined,
): TimeEntryType | null {
  switch (id) {
    case 'kommen':
    case 'gehen':
    case 'dienstgang':
      return id;
    case 'pause':
      return status === 'on_break' ? 'pause_ende' : 'pause_start';
    default:
      return null;
  }
}

/**
 * Allowed next stamp per status: the backend's stamp-sequence gate (#90,
 * _ERLAUBTE_FOLGETYPEN in clockin_service.py), grouped by the status each
 * last stamp leads to. A drift between the two turns the parity test red.
 */
const NEXT_STAMP_ALLOWED: Record<ClockStatus, readonly TimeEntryType[]> = {
  checked_out: ['kommen', 'dienstgang'],
  checked_in: ['pause_start', 'dienstgang', 'gehen'],
  on_break: ['pause_ende', 'gehen'],
};

/** ArbZG §5: taking up work fails while the rest period is active (arbzg_service.py). */
const ARBEITSAUFNAHME: readonly TimeEntryType[] = ['kommen', 'dienstgang', 'pause_ende'];

export const STAMP_SUCCESS_TEXT: Record<TimeEntryType, string> = {
  kommen: 'Eingestempelt — Arbeitszeit läuft',
  gehen: 'Ausgestempelt — Feierabend erfasst',
  pause_start: 'Pause gestartet',
  pause_ende: 'Pause beendet — Arbeitszeit läuft weiter',
  dienstgang: 'Dienstgang erfasst',
};

/**
 * Reason shown next to the star while the rest period blocks every work stamp -
 * the menu would otherwise look like it failed to load.
 */
export function ruhezeitHinweis(
  freiAb: string | null | undefined,
  zeitzone: string | undefined
): string {
  if (!freiAb) return 'Gesetzliche Ruhezeit — Stempeln gesperrt';
  try {
    const bis = new Intl.DateTimeFormat('de-DE', {
      timeZone: zeitzone || 'Europe/Berlin',
      hour: '2-digit',
      minute: '2-digit',
    }).format(new Date(freiAb));
    return `Ruhezeit bis ${bis} — Stempeln gesperrt`;
  } catch {
    return 'Gesetzliche Ruhezeit — Stempeln gesperrt';
  }
}

/**
 * Actions the dial offers: only stamps the server accepts in the given status
 * (sequence gate, rest period), narrowed to the user's selection. Falls back to
 * every accepted action when the selection has nothing to show. Without a known
 * status no stamp is offered at all - the dial sits in every page's layout.
 */
export function visibleDialActions(
  available: DialActionDef[],
  selected: DialActionId[],
  status: ClockStatus | null | undefined,
  ruhezeitAktiv: boolean,
): DialActionDef[] {
  const erlaubt = status ? NEXT_STAMP_ALLOWED[status] : [];
  const accepted = available.filter((a) => {
    const typ = dialStamp(a.id, status);
    if (typ === null) return true;
    return erlaubt.includes(typ) && !(ruhezeitAktiv && ARBEITSAUFNAHME.includes(typ));
  });
  const chosen = accepted.filter((a) => selected.includes(a.id)).slice(0, 6);
  return chosen.length > 0 ? chosen : accepted.slice(0, 6);
}
