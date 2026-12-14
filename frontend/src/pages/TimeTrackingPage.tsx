/**
 * TimeTrackingPage
 * Zeiterfassungs-Seite: Fokus-2:1-Anzeige, Auslands-Zeitzone (event_timezone),
 * Stempel-Panel + Auftragsbuchung + Historie mit Datumsfilter, Notiz & GoBD-Storno.
 */

import React from 'react';
import { MainLayout } from '../layouts';
import { BereichsHistorieButton } from '../components/audit';
import { BereichsLeitfaden } from '../components/common';
import {
  AuftragBuchungPanel,
  ClockInButton,
  HistoryEntryList,
  WorkDurationDisplay,
} from '../components/time';
import { SyncStatusIndicator } from '../components/sync/SyncStatusIndicator';
import { QuotaRecoveryBanner } from '../components/sync/QuotaRecoveryBanner';
import { useAuth } from '../hooks';
import { useSyncStatus } from '../hooks/useSyncStatus';

export const TimeTrackingPage: React.FC = () => {
  const { user, isAdmin } = useAuth();
  const { status, pendingOperations, unresolvedConflicts, lastSyncAt, syncNow } = useSyncStatus();
  const rawModus = user?.erfassungsmodus;
  const zeigeKommenGehen = isAdmin || !rawModus || rawModus === 'kommen_gehen';
  const zeigeAuftragsbuchung =
    isAdmin || rawModus === 'auftragsbezogen' || rawModus === 'kolonne' || rawModus === 'multikolonne';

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

        <QuotaRecoveryBanner />

        <WorkDurationDisplay />

        {zeigeKommenGehen && <ClockInButton className="max-w-none" />}

        {zeigeAuftragsbuchung && <AuftragBuchungPanel />}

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
