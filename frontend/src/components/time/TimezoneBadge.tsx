import React from 'react';
import { Globe } from 'lucide-react';
import { useI18n } from '../../i18n';
import { cn } from '../../utils';
import { formatHhMmInTimezone } from './timezones';

export interface TimezoneBadgeProps {
  timezone?: string | null;
  timestamp?: string | null;
  localTimeStr?: string | null;
  berlinTimeStr?: string | null;
  showDomestic?: boolean;
  compact?: boolean;
  className?: string;
}

export const TimezoneBadge: React.FC<TimezoneBadgeProps> = ({
  timezone,
  timestamp,
  localTimeStr,
  berlinTimeStr,
  showDomestic = false,
  compact = false,
  className,
}) => {
  const { t } = useI18n();
  const tz = timezone?.trim() || '';
  if (!tz) {
    if (!showDomestic) return null;
    return (
      <span
        data-testid="timezone-badge-domestic"
        title={t('timezone.badgeDomesticTooltip', { tz: 'Europe/Berlin' })}
        className={cn(
          'inline-flex items-center gap-1 rounded border border-ink-border bg-surface-sunken px-1.5 py-0.5 text-[11px] font-medium text-ink-muted',
          className
        )}
      >
        <Globe className="h-3 w-3 shrink-0" aria-hidden="true" />
        <span>Europe/Berlin</span>
      </span>
    );
  }

  const isForeign = tz !== 'Europe/Berlin';
  if (!isForeign) {
    if (!showDomestic) return null;
    return (
      <span
        data-testid="timezone-badge-domestic"
        title={t('timezone.badgeDomesticTooltip', { tz })}
        className={cn(
          'inline-flex items-center gap-1 rounded border border-ink-border bg-surface-sunken px-1.5 py-0.5 text-[11px] font-medium text-ink-muted',
          className
        )}
      >
        <Globe className="h-3 w-3 shrink-0" aria-hidden="true" />
        <span>{tz}</span>
      </span>
    );
  }

  const resolvedLocal = localTimeStr ?? formatHhMmInTimezone(timestamp, tz);
  const resolvedBerlin = berlinTimeStr ?? formatHhMmInTimezone(timestamp, 'Europe/Berlin');
  const timeDetail =
    resolvedLocal && resolvedBerlin
      ? t('timezone.badgeTimes', { localTime: resolvedLocal, berlinTime: resolvedBerlin })
      : resolvedLocal
        ? t('timezone.badgeLocalOnly', { localTime: resolvedLocal })
        : '';

  const tooltip = timeDetail ? `${tz} · ${timeDetail}` : tz;

  return (
    <span
      data-testid="timezone-badge-foreign"
      title={tooltip}
      className={cn(
        'inline-flex flex-wrap items-center gap-1 rounded border border-amber-700/35 bg-amber-50 font-semibold text-amber-950 [[data-theme=dark]_&]:border-amber-400/45 [[data-theme=dark]_&]:bg-amber-950/75 [[data-theme=dark]_&]:text-amber-100',
        compact ? 'px-1.5 py-0.5 text-[10px]' : 'px-2 py-0.5 text-[11px]',
        className
      )}
    >
      <Globe className="h-3 w-3 shrink-0" aria-hidden="true" />
      <span>{tz}</span>
      {timeDetail && <span className="font-medium tabular-nums">· {timeDetail}</span>}
    </span>
  );
};
