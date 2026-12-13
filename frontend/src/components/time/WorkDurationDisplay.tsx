/**
 * WorkDurationDisplay Component
 * Zeigt heute/Woche/Monat — client-seitig aus der History abgeleitet
 * (kein /stats-Endpoint im Backend; Anzeige-Ableitung, keine Abrechnung).
 */

import React from 'react';
import { Clock, Calendar, TrendingUp } from 'lucide-react';
import { Card, CardHeader, CardTitle, CardContent, Spinner, ErrorBanner, InfoTooltip } from '../common';
import { DOMAIN_TOOLTIPS } from '../../data/helpContent';
import { useTimeEntry } from '../../hooks';
import { formatHours } from '../../utils';

export const WorkDurationDisplay: React.FC = () => {
  const { dashboardStats, isLoadingEntries, error } = useTimeEntry();

  if (isLoadingEntries && !dashboardStats) {
    return (
      <Card variant="elevated">
        <CardContent>
          <Spinner size="md" />
        </CardContent>
      </Card>
    );
  }

  const stats = dashboardStats;

  return (
    <>
      <ErrorBanner message={error} className="mb-4" />

      {/* Asymmetrischer 2:1-Split (DESIGN.md): Links dominanter Tages-Zeitkoerper, rechts Woche & Monat */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3" data-testid="work-duration-split">
        <Card variant="elevated" className="zr-schichtkante-akzent lg:col-span-2">
          <CardHeader>
            <div className="flex items-center gap-2">
              <Clock className="h-5 w-5 text-primary-600" aria-hidden="true" />
              <CardTitle>Heute</CardTitle>
              <InfoTooltip
                title={DOMAIN_TOOLTIPS.arbzgNetto.title}
                text={DOMAIN_TOOLTIPS.arbzgNetto.text}
                align="left"
              />
            </div>
          </CardHeader>
          <CardContent className="flex flex-wrap items-end justify-between gap-4">
            <div className="text-4xl font-semibold tracking-tight tabular-nums text-ink sm:text-5xl">
              {stats ? formatHours(stats.today_hours) : '0 Std'}
            </div>
            {stats && (
              <div className="flex flex-wrap gap-6 text-sm tabular-nums text-ink-muted">
                <div>
                  <span className="block text-xs">Arbeit netto</span>
                  <span className="font-semibold text-ink">{formatHours(stats.today_work_hours)}</span>
                </div>
                <div>
                  <span className="block text-xs">Pause</span>
                  <span className="font-semibold text-ink">{formatHours(stats.today_pause_hours)}</span>
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-1">
          <Card variant="bordered">
            <CardContent className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-2 text-sm font-medium text-ink-muted">
                <Calendar className="h-4 w-4 text-ink-muted" aria-hidden="true" />
                <span>Diese Woche</span>
              </div>
              <span className="text-2xl font-semibold tabular-nums text-ink">
                {stats ? formatHours(stats.week_hours) : '0 Std'}
              </span>
            </CardContent>
          </Card>

          <Card variant="bordered">
            <CardContent className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-2 text-sm font-medium text-ink-muted">
                <TrendingUp className="h-4 w-4 text-ink-muted" aria-hidden="true" />
                <span>Dieser Monat</span>
              </div>
              <span className="text-2xl font-semibold tabular-nums text-ink">
                {stats ? formatHours(stats.month_hours) : '0 Std'}
              </span>
            </CardContent>
          </Card>
        </div>
      </div>
    </>
  );
};
