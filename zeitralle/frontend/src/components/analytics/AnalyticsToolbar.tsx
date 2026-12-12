/**
 * AnalyticsToolbar
 * Zeitraum-/Stichtagswahl und Export-Buttons ueber der Auswertung.
 */

import React from 'react';
import { Card, CardContent } from '../common';
import { ExportButtons } from './ExportButtons';
import { ZeitraumUmschalter } from './ZeitraumUmschalter';
import { formatDate } from '../../utils';
import type { AnalyticsZeitraum, ExportArt, ZeitraumTyp } from '../../types/analytics';

interface AnalyticsToolbarProps {
  zeitraum: ZeitraumTyp;
  onZeitraumChange: (wert: ZeitraumTyp) => void;
  stichtag: string;
  onStichtagChange: (wert: string) => void;
  onExport: (art: ExportArt) => void;
  exporting: ExportArt | null;
  canExport?: boolean;
  disabled: boolean;
  zeitraumInfo?: AnalyticsZeitraum;
  mitarbeiter?: number;
}

export const AnalyticsToolbar: React.FC<AnalyticsToolbarProps> = ({
  zeitraum,
  onZeitraumChange,
  stichtag,
  onStichtagChange,
  onExport,
  exporting,
  canExport = false,
  disabled,
  zeitraumInfo,
  mitarbeiter,
}) => (
  <Card variant="bordered">
    <CardContent>
      <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <div>
            <span className="mb-1 block text-xs font-medium text-ink-muted">
              Zeitraum
            </span>
            <ZeitraumUmschalter
              wert={zeitraum}
              onChange={onZeitraumChange}
              disabled={disabled}
            />
          </div>
          <div>
            <label
              htmlFor="analytics-stichtag"
              className="mb-1 block text-xs font-medium text-ink-muted"
            >
              Stichtag
            </label>
            <input
              id="analytics-stichtag"
              type="date"
              value={stichtag}
              onChange={(event) => onStichtagChange(event.target.value)}
              className="min-h-[44px] w-full rounded-lg border border-ink-strong bg-surface px-3 py-2 text-sm text-ink focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200 sm:w-auto"
            />
          </div>
        </div>

        {canExport && (
          <ExportButtons onExport={onExport} aktiv={exporting} disabled={disabled} />
        )}
      </div>

      {zeitraumInfo && (
        <p className="mt-3 text-xs text-ink-muted">
          {zeitraumInfo.label} · {formatDate(zeitraumInfo.von)} bis{' '}
          {formatDate(zeitraumInfo.bis)} · {mitarbeiter ?? 0} Mitarbeiter
        </p>
      )}
    </CardContent>
  </Card>
);
