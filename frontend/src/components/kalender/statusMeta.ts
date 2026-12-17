/**
 * Status-Metadaten der Team-Matrix (Icon, Kurz-/Langlabel, Farbklassen).
 * Ausgelagert, damit die Komponentendatei nur Komponenten exportiert
 * (Fast-Refresh-Regel) und die Metadaten separat testbar bleiben.
 */

import {
  AlertTriangle,
  CalendarClock,
  CalendarX2,
  CheckCircle2,
  Clock3,
  MinusCircle,
  Palmtree,
  ShieldAlert,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import type { MatrixStatus } from '../../types';

export interface StatusMeta {
  icon: LucideIcon;
  label: string;
  kurz: string;
  klassen: string;
}

export const STATUS_META: Record<MatrixStatus, StatusMeta> = {
  vollstaendig: {
    icon: CheckCircle2,
    label: 'Vollständig',
    kurz: 'Voll',
    klassen: 'border-green-200 bg-green-50 text-green-800',
  },
  offen: {
    icon: Clock3,
    label: 'Offene Schicht',
    kurz: 'Offen',
    klassen: 'border-primary-300 bg-primary-50 text-primary-ink',
  },
  unvollstaendig: {
    icon: AlertTriangle,
    label: 'Unvollständig',
    kurz: 'Lücke',
    klassen: 'border-amber-200 bg-amber-50 text-amber-900',
  },
  arbzg: {
    icon: ShieldAlert,
    label: 'ArbZG-Verstoß',
    kurz: 'ArbZG',
    klassen: 'border-red-200 bg-red-50 text-red-700',
  },
  fehlt: {
    icon: CalendarX2,
    label: 'Fehlbuchung',
    kurz: 'Fehlt',
    klassen: 'border-red-200 bg-red-50 text-red-700',
  },
  abwesend: {
    icon: Palmtree,
    label: 'Abwesend',
    kurz: 'Abwes.',
    klassen:
      'border-violet-300 bg-violet-50 text-violet-900 [[data-theme=dark]_&]:border-violet-400/40 [[data-theme=dark]_&]:bg-violet-950/50 [[data-theme=dark]_&]:text-violet-200',
  },
  frei: {
    icon: MinusCircle,
    label: 'Frei',
    kurz: 'Frei',
    klassen: 'border-ink-border bg-surface-sunken text-ink-muted',
  },
  zukunft: {
    icon: CalendarClock,
    label: 'Zukunft',
    kurz: '—',
    klassen: 'border-dashed border-ink-border bg-surface text-ink-muted',
  },
};
