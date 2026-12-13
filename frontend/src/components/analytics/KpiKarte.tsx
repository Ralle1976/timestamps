/**
 * KpiKarte — DESIGN.md v2
 * Ruhige Kennzahl-Karte: Graphit fuer neutrale Zahlen, Signalfarben nur fuer Status,
 * tabular-nums, keine gesperrten Grossbuchstaben-Labels, 1px Kante.
 */

import React from 'react';
import { Card, CardContent } from '../common';
import { cn } from '../../utils';
import type { KpiTone } from '../../types/analytics';

const TONE_STYLES: Record<KpiTone, { icon: string; value: string }> = {
  blue: { icon: 'bg-surface-sunken text-ink', value: 'text-ink' },
  green: { icon: 'bg-success-50 text-success-600', value: 'text-success-600' },
  amber: { icon: 'bg-warning-50 text-warning-600', value: 'text-warning-600' },
  red: { icon: 'bg-danger-50 text-danger-600', value: 'text-danger-600' },
  purple: { icon: 'bg-surface-sunken text-ink-muted', value: 'text-ink-muted' },
};

interface KpiKarteProps {
  title: string;
  value: string;
  hint?: React.ReactNode;
  tone?: KpiTone;
  icon: React.ComponentType<{ className?: string }>;
}

export const KpiKarte: React.FC<KpiKarteProps> = ({
  title,
  value,
  hint,
  tone = 'blue',
  icon: Icon,
}) => {
  const styles = TONE_STYLES[tone];
  return (
    <Card variant="bordered" padding="md" className="h-full">
      <CardContent>
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="text-xs font-medium text-ink-muted">
              {title}
            </p>
            <p className={cn('mt-1 break-words text-2xl font-semibold tabular-nums sm:text-3xl', styles.value)}>
              {value}
            </p>
          </div>
          <span className={cn('rounded-md p-2', styles.icon)}>
            <Icon className="h-5 w-5" aria-hidden="true" />
          </span>
        </div>
        {hint && <div className="mt-2 text-xs text-ink-muted">{hint}</div>}
      </CardContent>
    </Card>
  );
};
