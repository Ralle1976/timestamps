/**
 * HistoryEntryList Component
 * Zeiteintrags-Historie mit Datumsfilter (von/bis) und Load-more.
 * Backend liefert GET /zeiterfassung/history (timestamp desc, limit/offset).
 */

import React, { useEffect, useState } from 'react';
import { Calendar, ChevronDown } from 'lucide-react';
import { Card, CardHeader, CardTitle, CardContent, Spinner, Button, ErrorBanner, InfoTooltip } from '../common';
import { DOMAIN_TOOLTIPS } from '../../data/helpContent';
import { TimeEntryRow } from './TimeEntryRow';
import { useTimeEntry } from '../../hooks';
import { toDateString } from '../../utils';

export const HistoryEntryList: React.FC = () => {
  const {
    historyEntries,
    hasMoreHistory,
    isLoadingHistory,
    error,
    setHistoryRange,
    loadMoreHistory,
  } = useTimeEntry();

  const [von, setVon] = useState(() => {
    // Default: Anfang des laufenden Monats
    const today = toDateString(new Date());
    return `${today.slice(0, 7)}-01`;
  });
  const [bis, setBis] = useState(() => toDateString(new Date()));

  useEffect(() => {
    setHistoryRange(von, bis);
    // Bereichs-Neeladung nur bei explizitem Filter-Klick (siehe applyFilter)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const applyFilter = () => {
    if (bis < von) return;
    setHistoryRange(von, bis);
  };

  return (
    <Card variant="elevated">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-1.5">
            <CardTitle>Historie</CardTitle>
            <InfoTooltip
              title={DOMAIN_TOOLTIPS.gobdStorno.title}
              text={DOMAIN_TOOLTIPS.gobdStorno.text}
              align="left"
            />
          </div>
          <div className="flex flex-wrap items-end gap-2">
            <div>
              <label htmlFor="history-von" className="mb-1 block text-xs font-medium text-ink-muted">
                Von
              </label>
              <input
                id="history-von"
                type="date"
                value={von}
                max={bis}
                onChange={(e) => setVon(e.target.value)}
                className="min-h-[44px] rounded-lg border border-ink-border px-3 py-2 text-sm focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
              />
            </div>
            <div>
              <label htmlFor="history-bis" className="mb-1 block text-xs font-medium text-ink-muted">
                Bis
              </label>
              <input
                id="history-bis"
                type="date"
                value={bis}
                min={von}
                onChange={(e) => setBis(e.target.value)}
                className="min-h-[44px] rounded-lg border border-ink-border px-3 py-2 text-sm focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200"
              />
            </div>
            <Button size="sm" onClick={applyFilter} disabled={isLoadingHistory || bis < von}>
              <Calendar className="mr-1 h-4 w-4" />
              Anwenden
            </Button>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <ErrorBanner message={error} className="mb-3" />

        {isLoadingHistory && historyEntries.length === 0 ? (
          <Spinner size="md" />
        ) : historyEntries.length === 0 ? (
          <div className="py-8 text-center text-ink-muted">
            Keine Einträge im Zeitraum {von} – {bis}
          </div>
        ) : (
          <>
            <div className="space-y-3">
              {historyEntries.map((entry) => (
                <TimeEntryRow key={entry.id} entry={entry} showDate />
              ))}
            </div>
            {hasMoreHistory && (
              <div className="mt-4 flex justify-center">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={loadMoreHistory}
                  isLoading={isLoadingHistory}
                >
                  <ChevronDown className="mr-1 h-4 w-4" />
                  Weitere Einträge laden
                </Button>
              </div>
            )}
            {!hasMoreHistory && (
              <p className="mt-4 text-center text-xs text-ink-muted">
                Alle Einträge im Zeitraum geladen
              </p>
            )}
          </>
        )}
      </CardContent>
    </Card>
  );
};
