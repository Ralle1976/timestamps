/**
 * TimeTrackingPage
 * Zeiterfassungs-Seite: Fokus-2:1-Anzeige, Auslands-Zeitzone (event_timezone),
 * Stempel-Panel + Auftragsbuchung + Historie mit Datumsfilter, Notiz & GoBD-Storno.
 */

import React from 'react';
import { MainLayout } from '../layouts';
import { BereichsHistorieButton } from '../components/audit';
import { BereichsLeitfaden, Card, CardContent } from '../components/common';
import {
  AuftragBuchungPanel,
  ClockInButton,
  HistoryEntryList,
  TimezoneSelector,
  WorkDurationDisplay,
} from '../components/time';
import { SyncStatusIndicator } from '../components/sync/SyncStatusIndicator';
import { useTimeEntry } from '../hooks';
import { useSyncStatus } from '../hooks/useSyncStatus';

export const TimeTrackingPage: React.FC = () => {
  const { status, pendingOperations, unresolvedConflicts, lastSyncAt, syncNow } = useSyncStatus();
  const { selectedTimezone, setSelectedTimezone } = useTimeEntry();

  return (
    <MainLayout>
      <div className="space-y-6">
        <div className="zr-schichtkante-akzent flex flex-col gap-4 rounded-lg border border-ink-border bg-surface px-4 py-4 shadow-sm sm:flex-row sm:items-start sm:justify-between sm:px-5">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
              Zeiterfassung
            </h1>
            <p className="mt-1 text-sm text-ink-muted">
              Stempeln, Einsatz-Zeitzone wählen, Auftragszeiten buchen und erfasste Zeiten
              prüfen (Notiz &amp; GoBD-Storno).
            </p>
          </div>
          <SyncStatusIndicator
            status={status}
            pendingOperations={pendingOperations}
            unresolvedConflicts={unresolvedConflicts}
            lastSyncAt={lastSyncAt ?? undefined}
            onSync={() => {
              void syncNow();
            }}
          />
        </div>

        <WorkDurationDisplay />

        {/* 2:1-Fokus-Split: Stempelaktion links, Zeitzonen-Kontext rechts */}
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
          <div className="xl:col-span-2">
            <ClockInButton className="max-w-none" />
          </div>
          <Card variant="bordered">
            <CardContent>
              <TimezoneSelector
                value={selectedTimezone}
                onChange={setSelectedTimezone}
              />
            </CardContent>
          </Card>
        </div>

        <AuftragBuchungPanel />

        <HistoryEntryList />

        <BereichsLeitfaden
          kurzbeschreibung="Hier prüfen und ergänzen Sie Ihre erfassten Zeiten (Notiz nachtragen oder nach GoBD mit Begründung stornieren)."
          schritte={[
            'Bei Auslandseinsätzen wählen Sie die lokale IANA-Zeitzone vor dem Stempeln.',
            'Unter „Auftragsbuchung“ ordnen Sie Arbeitszeit konkreten Kundenaufträgen zu (Schicht B).',
            'Änderungen oder Stornos werden revisionssicher im Änderungsverlauf festgehalten.',
          ]}
        />

        <BereichsHistorieButton bereich="zeiterfassung" label="Änderungshistorie Zeiterfassung" />
      </div>
    </MainLayout>
  );
};
