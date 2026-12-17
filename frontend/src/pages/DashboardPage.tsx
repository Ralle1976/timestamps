/**
 * DashboardPage — Mitarbeiter- & Kolonnenfuehrer-Stempelbereich ("Meine Zeit")
 *
 * Kristallklarer Modus-Umschalter zwischen:
 *   1. Kommen / Gehen (Tagesarbeitszeit, Pause, Feierabend)
 *   2. Auftragsbezogen (Projekt-/Baustellen-Buchung ueber AuftragBuchungPanel)
 */

import React, { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Briefcase, Clock } from 'lucide-react';
import { MainLayout } from '../layouts';
import { BereichsHistorieButton } from '../components/audit';
import { BereichsLeitfaden } from '../components/common';
import { SyncStatusIndicator } from '../components/sync/SyncStatusIndicator';
import { QuotaRecoveryBanner } from '../components/sync/QuotaRecoveryBanner';
import {
  AuftragBuchungPanel,
  ClockInButton,
  TodayEntryList,
  WorkDurationDisplay,
} from '../components/time';
import { TeamSelector } from '../components/team';
import { useAuth, useModuleFlags } from '../hooks';
import { useSyncStatus } from '../hooks/useSyncStatus';
import { displayName } from '../types';

type StempelModus = 'kommen_gehen' | 'auftragsbezogen';

const MODUS_HINT: Record<string, string> = {
  kommen_gehen: 'Zugewiesener Erfassungsmodus: Kommen / Gehen (Tageszeit)',
  auftragsbezogen: 'Zugewiesener Erfassungsmodus: Auftragsbezogen (Einzelbuchung)',
  kolonne: 'Zugewiesener Erfassungsmodus: Kolonne (Teamauswahl)',
  multikolonne: 'Zugewiesener Erfassungsmodus: Multikolonne (Komplette Kolonne)',
};

export const DashboardPage: React.FC = () => {
  const { user, isKolonnenführer } = useAuth();
  const { istAktiv } = useModuleFlags();
  const { status, pendingOperations, unresolvedConflicts, lastSyncAt, syncNow } = useSyncStatus();
  const [searchParams] = useSearchParams();
  const auftragsbuchungAktiv = istAktiv('auftragsbuchung');

  const rawModus = user?.erfassungsmodus;
  const queryModus = searchParams.get('modus');
  const modus: StempelModus =
    rawModus === 'auftragsbezogen' || rawModus === 'kolonne' || rawModus === 'multikolonne'
      ? auftragsbuchungAktiv
        ? 'auftragsbezogen'
        : 'kommen_gehen'
      : rawModus === 'kommen_gehen'
        ? 'kommen_gehen'
        : (queryModus === 'auftrag' || queryModus === 'auftragsbezogen') && auftragsbuchungAktiv
          ? 'auftragsbezogen'
          : 'kommen_gehen';

  const hatKolonnenModus = rawModus === 'kolonne' || rawModus === 'multikolonne';
  const [selectedTeamId, setSelectedTeamId] = useState<string | null>(
    user?.kolonne_id || null
  );
  const showTeamSelector =
    modus === 'kommen_gehen' &&
    (hatKolonnenModus || isKolonnenführer || (user?.kolonnen?.length ?? 0) > 1);

  return (
    <MainLayout>
      <div className="space-y-4 sm:space-y-6">
        {/* Kopfbereich */}
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-ink sm:text-3xl">
              Willkommen, {user ? displayName(user) : 'Mitarbeiter'}!
            </h1>
            <p className="mt-1 text-xs text-ink-muted sm:text-base">
              Erfassen Sie Ihre Arbeitszeit klar, mobil und revisionssicher.
            </p>
          </div>
          <div data-testid="dashboard-sync-status">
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
        </div>

        <QuotaRecoveryBanner />

        {/* Zugewiesener Erfassungsmodus (strikte Trennung: entweder Kommen/Gehen ODER Auftragsbuchung) */}
        <div
          data-testid="assigned-erfassungsmodus-banner"
          className="inline-flex items-center gap-2 rounded-lg border border-primary-600/30 bg-primary-50/60 px-3.5 py-2 text-xs font-semibold text-primary-ink sm:text-sm"
        >
          {modus === 'kommen_gehen' ? (
            <Clock className="h-4 w-4 shrink-0 text-primary-ink" aria-hidden="true" />
          ) : (
            <Briefcase className="h-4 w-4 shrink-0 text-primary-ink" aria-hidden="true" />
          )}
          <span>{MODUS_HINT[rawModus ?? modus]}</span>
        </div>

        {modus === 'kommen_gehen' ? (
          <>
            {/* Kolonnen-Auswahl nur bei Kolonnenführer oder Multikolonne */}
            {showTeamSelector && (
              <div className="max-w-md">
                <h2 className="mb-2 text-base font-semibold text-ink">Kolonne wählen</h2>
                <TeamSelector value={selectedTeamId || ''} onChange={setSelectedTeamId} />
              </div>
            )}

            {/* Zentrale Stempel-Karte direkt sichtbar oberhalb des Falzes */}
            <div className="flex justify-center">
              <ClockInButton kolonneId={selectedTeamId || undefined} />
            </div>
          </>
        ) : (
          <AuftragBuchungPanel showAssignedModusHint={false} />
        )}

        {/* Tages-Übersicht */}
        <WorkDurationDisplay />

        {/* Heutige Einträge */}
        <TodayEntryList />

        <BereichsLeitfaden
          kurzbeschreibung={
            modus === 'kommen_gehen'
              ? 'Verfolgen Sie hier Ihre tägliche Arbeitszeit, Ihre Summen für heute, Woche und Monat sowie Ihre heutigen Buchungen.'
              : 'Buchen Sie hier Ihre Arbeitszeit direkt auf Aufträge und prüfen Sie Ihre Tages-, Wochen- und Monatswerte.'
          }
          schritte={
            modus === 'kommen_gehen'
              ? [
                  ...(showTeamSelector
                    ? [
                        'Wählen Sie unter „Kolonne wählen“ bei Bedarf Ihre aktive Kolonne vor dem Einstempeln.',
                      ]
                    : []),
                  'Starten Sie den Arbeitstag über „Arbeit starten (Kommen)“, erfassen Sie Pausen mit „Pause starten“ / „Pause beenden“ und beenden Sie den Tag mit „Feierabend (Gehen)“.',
                  'Ihre laufenden Summen sehen Sie unter „Heute“ und die einzelnen Buchungen unter „Heutige Einträge“; ältere Buchungen öffnet „Meine Änderungs- & Stempelhistorie“.',
                ]
              : [
                  ...(hatKolonnenModus
                    ? [
                        'Wählen Sie im Bereich „Auftragsbuchung“ unter „Kolonne“ Ihre Kolonne sowie unter „Auftrag wählen (1-Klick)“ den gewünschten Auftrag.',
                      ]
                    : [
                        'Tippen Sie im Bereich „Auftragsbuchung“ unter „Auftrag wählen (1-Klick)“ auf einen Auftrag oder auf „Interner Auftrag (Gemeinkosten)“, um die Buchung zu starten.',
                      ]),
                  'Für einen Aufgabenwechsel tippen Sie auf den nächsten Auftrag und bestätigen den Wechsel im Dialog.',
                  'Ihre Summen und Buchungen finden Sie direkt unter „Heute“, „Heutige Einträge“ sowie über „Meine Änderungs- & Stempelhistorie“.',
                ]
          }
        />

        <BereichsHistorieButton bereich="zeiterfassung" label="Meine Änderungs- & Stempelhistorie" />
      </div>
    </MainLayout>
  );
};
