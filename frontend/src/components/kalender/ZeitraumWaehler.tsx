/**
 * ZeitraumWaehler — beliebiger Zeitraum (z. B. 01.11.–28.12.) plus
 * Schnellauswahl. Die Grenzen werden als lokale Kalendertage behandelt.
 */

import React from 'react';
import { addDays, toIsoDate } from '../../utils/kalender';

interface ZeitraumWaehlerProps {
  von: string;
  bis: string;
  onChange: (von: string, bis: string) => void;
  disabled?: boolean;
}

function schnellwahl(): { label: string; von: string; bis: string }[] {
  const heute = new Date();
  const monatsStart = new Date(heute.getFullYear(), heute.getMonth(), 1);
  const wochenStart = addDays(heute, -((heute.getDay() + 6) % 7));
  return [
    {
      label: 'Diese Woche',
      von: toIsoDate(wochenStart),
      bis: toIsoDate(addDays(wochenStart, 6)),
    },
    {
      label: 'Dieser Monat',
      von: toIsoDate(monatsStart),
      bis: toIsoDate(new Date(heute.getFullYear(), heute.getMonth() + 1, 0)),
    },
    {
      label: 'Letzte 30 Tage',
      von: toIsoDate(addDays(heute, -29)),
      bis: toIsoDate(heute),
    },
  ];
}

export const ZeitraumWaehler: React.FC<ZeitraumWaehlerProps> = ({
  von,
  bis,
  onChange,
  disabled = false,
}) => {
  const ungueltig = bis < von;
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-end gap-2">
        <div>
          <label htmlFor="kalender-von" className="mb-1 block text-xs font-medium text-ink-muted">
            Von
          </label>
          <input
            id="kalender-von"
            type="date"
            value={von}
            max={bis}
            disabled={disabled}
            onChange={(e) => onChange(e.target.value, bis)}
            className="min-h-[44px] rounded-lg border border-ink-border px-3 py-2 text-sm focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
          />
        </div>
        <div>
          <label htmlFor="kalender-bis" className="mb-1 block text-xs font-medium text-ink-muted">
            Bis
          </label>
          <input
            id="kalender-bis"
            type="date"
            value={bis}
            min={von}
            disabled={disabled}
            onChange={(e) => onChange(von, e.target.value)}
            className="min-h-[44px] rounded-lg border border-ink-border px-3 py-2 text-sm focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
          />
        </div>
      </div>

      <div className="flex flex-wrap gap-1.5">
        {schnellwahl().map((wahl) => (
          <button
            key={wahl.label}
            type="button"
            disabled={disabled}
            onClick={() => onChange(wahl.von, wahl.bis)}
            className="min-h-[44px] rounded-md border border-ink-border bg-surface px-3 py-2 text-xs font-medium text-ink transition-colors hover:bg-surface-sunken focus:outline-none focus:ring-2 focus:ring-primary-500 focus:ring-offset-1 disabled:opacity-50"
          >
            {wahl.label}
          </button>
        ))}
      </div>

      {ungueltig && (
        <p role="alert" className="text-xs font-medium text-red-700">
          Das Bis-Datum liegt vor dem Von-Datum.
        </p>
      )}
    </div>
  );
};
