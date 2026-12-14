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
  const modus: StempelModus =
    rawModus === 'auftragsbezogen' || rawModus === 'kolonne' || rawModus === 'multikolonne'
      ? auftragsbuchungAktiv
        ? 'auftragsbezogen'
        : 'kommen_gehen'
      : rawModus === 'kommen_gehen'
        ? 'kommen_gehen'
        : searchParams.get('modus') === 'auftrag' && auftragsbuchungAktiv
          ? 'auftragsbezogen'
          : 'kommen_gehen';

  const [selectedTeamId, setSelectedTeamId] = useState<string | null>(
    user?.kolonne_id || null
  );
  const showTeamSelector =
    modus === 'kommen_gehen' && (isKolonnenführer || (user?.kolonnen?.length ?? 0) > 1);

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
              {MODUS_HINT[rawModus ?? modus] ?? 'Erfassen Sie Ihre Arbeitszeit klar und revisionssicher.'}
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
          className="inline-flex items-center gap-2 rounded-lg border border-primary-600/30 bg-primary-50/60 px-3.5 py-2 text-xs font-semibold text-primary-800 sm:text-sm"
        >
          {modus === 'kommen_gehen' ? (
            <Clock className="h-4 w-4 shrink-0 text-primary-600" aria-hidden="true" />
          ) : (
            <Briefcase className="h-4 w-4 shrink-0 text-primary-600" aria-hidden="true" />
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
          <AuftragBuchungPanel />
        )}

        {/* Tages-Übersicht */}
        <WorkDurationDisplay />

        {/* Heutige Einträge */}
        <TodayEntryList />

        <BereichsLeitfaden
          kurzbeschreibung="Wählen Sie oben zwischen einfacher Tageszeiterfassung (Kommen/Gehen) und auftragsbezogener Buchung."
          schritte={[
            'Im Modus „Kommen / Gehen“ starten Sie den Arbeitstag, buchen gesetzliche Pausen (ArbZG §4: 30 Min. ab 6 Std., 45 Min. ab 9 Std.) und beenden mit „Feierabend (Gehen)“.',
            'Im Modus „Auftragsbezogen“ starten und wechseln Sie laufende Arbeiten direkt auf einen konkreten Auftrag.',
            'Detaillierte Rückblicke und Stornos mit Begründung finden Sie jederzeit unter „Zeiterfassung“.',
          ]}
        />

        <BereichsHistorieButton bereich="zeiterfassung" label="Meine Änderungs- & Stempelhistorie" />
      </div>
    </MainLayout>
  );
};
