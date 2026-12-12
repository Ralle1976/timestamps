/**
 * TodayEntryList Component
 * Heutige Einträge (Dashboard) inkl. Notiz-Bearbeitung und Storno (mit Grund)
 */

import React from 'react';
import { Clock } from 'lucide-react';
import { Card, CardHeader, CardTitle, CardContent, EmptyState, Spinner, ErrorBanner } from '../common';
import { TimeEntryRow } from './TimeEntryRow';
import { useTimeEntry } from '../../hooks';

export const TodayEntryList: React.FC = () => {
  const { todayEntries, isLoadingEntries, error } = useTimeEntry();

  if (isLoadingEntries && todayEntries.length === 0) {
    return (
      <Card variant="elevated">
        <CardContent>
          <Spinner size="md" />
        </CardContent>
      </Card>
    );
  }

  return (
    <Card variant="elevated">
      <CardHeader>
        <CardTitle>Heutige Einträge</CardTitle>
      </CardHeader>
      <CardContent>
        <ErrorBanner message={error} className="mb-3" />

        {todayEntries.length === 0 ? (
          <EmptyState
            icon={Clock}
            title="Noch keine Einträge für heute"
            description="Starten Sie Ihre Arbeitszeit über die Stempeluhr oder buchen Sie direkt auf einen Auftrag."
          />
        ) : (
          <div className="space-y-3">
            {todayEntries.map((entry) => (
              <TimeEntryRow key={entry.id} entry={entry} />
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
};
