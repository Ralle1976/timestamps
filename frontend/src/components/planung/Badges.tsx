/**
 * Planung: Ampel- und Status-Badges (MS 9)
 * Signalfarben nur für Status, immer mit Text (nie nur Farbe).
 */

import React from 'react';
import { AlertTriangle, CheckCircle2, CircleSlash, Clock3 } from 'lucide-react';
import { cn } from '../../utils';
import type { Ampel, KonfliktGrad, PlanStatus } from '../../types';
import { PLAN_STATUS_LABEL } from '../../utils';

const AMPEL_STIL: Record<Ampel, { text: string; icon: React.ComponentType<{ className?: string }> }> = {
  gruen: { text: 'text-green-700 bg-green-50 border-green-200', icon: CheckCircle2 },
  gelb: { text: 'text-warning-600 bg-warning-50 border-warning-600/35', icon: AlertTriangle },
  rot: { text: 'text-red-700 bg-red-50 border-red-200', icon: AlertTriangle },
  grau: { text: 'text-ink-muted bg-surface-sunken border-ink-border', icon: CircleSlash },
};

const AMPEL_LABEL: Record<Ampel, string> = {
  gruen: 'frei',
  gelb: 'knapp',
  rot: 'überbucht',
  grau: 'keine Daten',
};

export const AmpelBadge: React.FC<{ ampel: Ampel; label?: string }> = ({ ampel, label }) => {
  const { text, icon: Icon } = AMPEL_STIL[ampel];
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[11px] font-medium tabular-nums',
        text
      )}
    >
      <Icon className="h-3 w-3" aria-hidden="true" />
      {label ?? AMPEL_LABEL[ampel]}
    </span>
  );
};

const STATUS_STIL: Record<PlanStatus, string> = {
  entwurf: 'border-ink-border bg-surface-sunken text-ink-muted',
  vorgemerkt: 'border-primary-200 bg-primary-50 text-primary-ink',
  freigegeben: 'border-green-200 bg-green-50 text-green-700',
  bestaetigt: 'border-emerald-200 bg-emerald-50 text-emerald-700',
  abgeschlossen: 'border-ink-border bg-surface-sunken text-ink',
  entfallen: 'border-red-200 bg-red-50 text-red-700 line-through',
};

export const StatusBadge: React.FC<{ status: PlanStatus; className?: string }> = ({
  status,
  className,
}) => (
  <span
    className={cn(
      'inline-flex items-center rounded-md border px-1.5 py-0.5 text-[11px] font-medium',
      STATUS_STIL[status],
      className
    )}
  >
    {PLAN_STATUS_LABEL[status]}
  </span>
);

export const GradIcon: React.FC<{ grad: KonfliktGrad; className?: string }> = ({ grad, className }) => {
  if (grad === 'blockiert') {
    return <AlertTriangle className={cn('h-4 w-4 text-red-600', className)} aria-hidden="true" />;
  }
  return <Clock3 className={cn('h-4 w-4 text-amber-600', className)} aria-hidden="true" />;
};
