/**
 * TimezoneSelector Component (Wave 3C §12.4 Auslands-Zeitzone)
 * IANA-Zeitzonen-Auswahl für Stempelungen (event_timezone) mit
 * klarer Ortszeit-, Referenz- und UTC-Tagesgrenzen-Anzeige.
 */

import React, { useMemo } from 'react';
import { Globe } from 'lucide-react';
import { InlineAlert } from '../common';
import { useI18n } from '../../i18n';
import { STANDARD_IANA_TIMEZONES } from './timezones';

function formatInTz(date: Date, timeZone: string, opts: Intl.DateTimeFormatOptions): string {
  try {
    return new Intl.DateTimeFormat('de-DE', { ...opts, timeZone }).format(date);
  } catch {
    return new Intl.DateTimeFormat('de-DE', opts).format(date);
  }
}

export interface TimezoneSelectorProps {
  value: string;
  onChange: (tz: string) => void;
  disabled?: boolean;
  compact?: boolean;
}

export const TimezoneSelector: React.FC<TimezoneSelectorProps> = ({
  value,
  onChange,
  disabled = false,
  compact = false,
}) => {
  const { t } = useI18n();

  const options = useMemo(() => {
    const hasCurrent = STANDARD_IANA_TIMEZONES.some((z) => z.value === value);
    if (!value || hasCurrent) return STANDARD_IANA_TIMEZONES;
    return [{ value, label: `${value} (Gerät)` }, ...STANDARD_IANA_TIMEZONES];
  }, [value]);

  const now = new Date();
  const isAbroad = value !== 'Europe/Berlin';
  const localTimeStr = formatInTz(now, value, {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
  const berlinTimeStr = formatInTz(now, 'Europe/Berlin', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
  const localDateKey = formatInTz(now, value, { year: 'numeric', month: '2-digit', day: '2-digit' });
  const utcDateKey = formatInTz(now, 'UTC', { year: 'numeric', month: '2-digit', day: '2-digit' });
  const utcBoundaryDiffers = localDateKey !== utcDateKey;

  return (
    <div className={compact ? 'space-y-2' : 'space-y-2.5'} data-testid="timezone-selector-box">
      <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
        <span className="inline-flex items-center gap-1.5 text-ink">
          <Globe className="h-3.5 w-3.5 text-primary-600" aria-hidden="true" />
          <span>{t('timezone.label')}</span>
        </span>
        <select
          aria-label={t('timezone.label')}
          data-testid="event-timezone-select"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          disabled={disabled}
          className="min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink"
        >
          {options.map((tz) => (
            <option key={tz.value} value={tz.value}>
              {tz.label}
            </option>
          ))}
        </select>
      </label>

      {isAbroad && (
        <InlineAlert
          variant={utcBoundaryDiffers ? 'warning' : 'info'}
          data-testid="abroad-timezone-notice"
        >
          <div className="space-y-1 text-xs">
            <p className="font-medium text-ink">{t('timezone.deviatingHint')}</p>
            <div className="flex flex-wrap gap-x-4 gap-y-1 tabular-nums text-ink-muted">
              <span>
                <strong>{t('timezone.localTime')} ({value}):</strong> {localTimeStr}
              </span>
              <span>
                <strong>{t('timezone.berlinRef')}:</strong> {berlinTimeStr}
              </span>
            </div>
            {utcBoundaryDiffers && (
              <p className="font-medium text-warning-600">
                {t('timezone.utcBoundaryWarning', {
                  localDate: localDateKey,
                  utcDate: utcDateKey,
                })}
              </p>
            )}
          </div>
        </InlineAlert>
      )}
    </div>
  );
};
