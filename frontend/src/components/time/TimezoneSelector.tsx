import React, { useMemo, useState } from 'react';
import { AlertTriangle, Globe, RotateCcw, SlidersHorizontal } from 'lucide-react';
import { useI18n } from '../../i18n';
import { InlineAlert } from '../common';
import { STANDARD_IANA_TIMEZONES, detectDeviceTimezone } from './timezones';

function formatInTz(date: Date, timeZone: string, opts: Intl.DateTimeFormatOptions): string {
  try {
    return new Intl.DateTimeFormat('de-DE', { ...opts, timeZone }).format(date);
  } catch {
    return new Intl.DateTimeFormat('de-DE', opts).format(date);
  }
}

function formatOffsetLabel(date: Date, timeZone: string): string {
  try {
    const parts = new Intl.DateTimeFormat('de-DE', {
      timeZone,
      timeZoneName: 'shortOffset',
    }).formatToParts(date);
    const offset = parts.find((p) => p.type === 'timeZoneName')?.value ?? '';
    if (timeZone === 'Europe/Berlin') {
      const shortNameParts = new Intl.DateTimeFormat('de-DE', {
        timeZone,
        timeZoneName: 'short',
      }).formatToParts(date);
      const shortName = shortNameParts.find((p) => p.type === 'timeZoneName')?.value ?? 'MEZ';
      // Geschuetzte Leerzeichen: das Label bleibt zusammen, die Zeile bricht vor der
      // Klammer statt mitten im Label ("(MEZ ·" / "GMT+1)").
      return offset ? `${shortName}\u00A0·\u00A0${offset}` : shortName;
    }
    return offset || timeZone;
  } catch {
    return timeZone === 'Europe/Berlin' ? 'MEZ/MESZ' : timeZone;
  }
}

export interface TimezoneSelectorProps {
  value: string;
  onChange: (tz: string) => void;
  disabled?: boolean;
  compact?: boolean;
  defaultEditing?: boolean;
}

export const TimezoneSelector: React.FC<TimezoneSelectorProps> = ({
  value,
  onChange,
  disabled = false,
  compact = false,
  defaultEditing = false,
}) => {
  const { t } = useI18n();
  const [isEditing, setIsEditing] = useState(defaultEditing);

  const deviceTimezone = useMemo(() => detectDeviceTimezone(), []);

  const options = useMemo(() => {
    const hasCurrent = STANDARD_IANA_TIMEZONES.some((z) => z.value === value);
    const base = hasCurrent
      ? STANDARD_IANA_TIMEZONES
      : value
        ? [{ value, label: `${value} (Gerät)` }, ...STANDARD_IANA_TIMEZONES]
        : STANDARD_IANA_TIMEZONES;
    if (!deviceTimezone || base.some((z) => z.value === deviceTimezone)) {
      return base;
    }
    return [{ value: deviceTimezone, label: `${deviceTimezone} (Gerät)` }, ...base];
  }, [value, deviceTimezone]);

  const now = new Date();
  const effectiveDeviceTz =
    deviceTimezone && deviceTimezone !== 'UTC' ? deviceTimezone : 'Europe/Berlin';
  const effectiveValue = value || effectiveDeviceTz;
  const offsetLabel = formatOffsetLabel(now, effectiveValue);
  const isAbroad = effectiveValue !== 'Europe/Berlin';
  const differsFromDevice = effectiveValue !== effectiveDeviceTz;

  const localTimeStr = formatInTz(now, effectiveValue, {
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
  const localDateKey = formatInTz(now, effectiveValue, {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  });
  const utcDateKey = formatInTz(now, 'UTC', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  });
  const utcBoundaryDiffers = localDateKey !== utcDateKey;

  const handleResetToDevice = () => {
    const targetTz = deviceTimezone === 'UTC' ? 'Europe/Berlin' : deviceTimezone;
    onChange(targetTz);
    setIsEditing(false);
  };

  return (
    <div className={compact ? 'space-y-2' : 'space-y-2.5'} data-testid="timezone-selector-box">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-ink-border bg-surface-sunken/70 px-3 py-2 text-xs">
        <span
          data-testid="timezone-readonly-chip"
          className="inline-flex min-w-0 basis-full items-center gap-1.5 font-medium text-ink sm:basis-auto"
        >
          <Globe className="h-3.5 w-3.5 shrink-0 text-primary-ink" aria-hidden="true" />
          <span className="break-words">
            {isAbroad || differsFromDevice
              ? t('timezone.selectedZone', { tz: effectiveValue, offset: offsetLabel })
              : t('timezone.autoDetected', { tz: effectiveValue, offset: offsetLabel })}
          </span>
        </span>

        <div className="flex flex-wrap items-center gap-2">
          {isAbroad && (
            <button
              type="button"
              onClick={handleResetToDevice}
              disabled={disabled}
              data-testid="reset-device-timezone-btn"
              className="inline-flex min-h-[44px] items-center gap-1 rounded border border-ink-border bg-surface px-2.5 py-2 text-xs font-medium text-ink hover:bg-surface-sunken disabled:opacity-60"
            >
              <RotateCcw className="h-3 w-3 shrink-0" aria-hidden="true" />
              <span>{t('timezone.resetToDeviceBtn')}</span>
            </button>
          )}
          <button
            type="button"
            onClick={() => setIsEditing((prev) => !prev)}
            disabled={disabled}
            aria-expanded={isEditing}
            data-testid="timezone-edit-toggle-btn"
            className="inline-flex min-h-[44px] items-center gap-1 rounded border border-ink-border bg-surface px-2.5 py-2 text-xs font-medium text-ink hover:bg-primary-50 disabled:opacity-60"
          >
            <SlidersHorizontal className="h-3 w-3 shrink-0 text-primary-ink" aria-hidden="true" />
            <span>{isEditing ? t('timezone.hideSelectorBtn') : t('timezone.changeAbroadBtn')}</span>
          </button>
        </div>
      </div>

      {isEditing && (
        <div className="rounded-md border border-ink-border bg-surface p-2.5">
          <label className="flex flex-col gap-1 text-xs font-medium text-ink-muted">
            <span className="inline-flex items-center gap-1.5 text-ink">
              <Globe className="h-3.5 w-3.5 text-primary-ink" aria-hidden="true" />
              <span>{t('timezone.label')}</span>
            </span>
            <select
              aria-label={t('timezone.label')}
              data-testid="event-timezone-select"
              value={effectiveValue}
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
        </div>
      )}

      {isAbroad && (
        <InlineAlert
          variant={utcBoundaryDiffers ? 'warning' : 'info'}
          data-testid="abroad-timezone-notice"
        >
          <div className="space-y-1 text-xs">
            <p className="flex items-start gap-1.5 font-semibold text-ink">
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warning-600" aria-hidden="true" />
              <span>
                {differsFromDevice
                  ? t('timezone.abroadOverrideWarning', {
                      tz: effectiveValue,
                      deviceTz: deviceTimezone,
                    })
                  : t('timezone.deviatingHint')}
              </span>
            </p>
            <div className="flex flex-wrap gap-x-4 gap-y-1 tabular-nums text-ink-muted">
              <span>
                <strong>
                  {t('timezone.localTime')} ({effectiveValue}):
                </strong>{' '}
                {localTimeStr}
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
