/**
 * DashboardPage — Mitarbeiter- & Kolonnenfuehrer-Stempelbereich ("Meine Zeit")
 *
 * Kristallklarer Modus-Umschalter zwischen:
 *   1. Kommen / Gehen (Tagesarbeitszeit, Pause, Feierabend)
 *   2. Auftragsbezogen (Projekt-/Baustellen-Buchung ueber AuftragBuchungPanel)
 */

import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Briefcase, Clock } from 'lucide-react';
import { MainLayout } from '../layouts';
import { BereichsHistorieButton } from '../components/audit';
import { BereichsLeitfaden } from '../components/common';
import { SyncStatusIndicator } from '../components/sync/SyncStatusIndicator';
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
import { cn } from '../utils';

type StempelModus = 'kommen_gehen' | 'auftragsbezogen';

export const DashboardPage: React.FC = () => {
  const { user, isKolonnenführer } = useAuth();
  const { istAktiv } = useModuleFlags();
  const { status, pendingOperations, unresolvedConflicts, lastSyncAt, syncNow } = useSyncStatus();
  const [searchParams] = useSearchParams();
  const [modus, setModus] = useState<StempelModus>(
    searchParams.get('modus') === 'auftrag' ? 'auftragsbezogen' : 'kommen_gehen'
  );
  useEffect(() => {
    const q = searchParams.get('modus');
    if (q === 'auftrag') setModus('auftragsbezogen');
    else if (q === 'zeit') setModus('kommen_gehen');
  }, [searchParams]);
  const [selectedTeamId, setSelectedTeamId] = useState<string | null>(
    user?.kolonne_id || null
  );
  const showTeamSelector =
    isKolonnenführer || (user?.kolonnen?.length ?? 0) > 1;
  const auftragsbuchungAktiv = istAktiv('auftragsbuchung');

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
              Erfassen Sie Ihre Arbeitszeit per Kommen/Gehen oder direkt auftragsbezogen.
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

        {/* Klarer Modus-Umschalter: Kommen/Gehen vs. Auftragsbezogen */}
        <section aria-label="Erfassungsmodus wählen">
          <div
            role="tablist"
            aria-label="Stempelmodus"
            className="grid grid-cols-1 gap-2 rounded-lg border border-ink-border bg-surface p-1.5 sm:grid-cols-2"
          >
            <button
              type="button"
              role="tab"
              aria-selected={modus === 'kommen_gehen'}
              data-testid="stempel-modus-kommen-gehen"
              onClick={() => setModus('kommen_gehen')}
              className={cn(
                'flex min-h-[48px] items-center justify-center gap-2 rounded-md px-4 py-2.5 text-sm font-semibold transition-colors duration-150',
                modus === 'kommen_gehen'
                  ? 'bg-primary-600 text-white'
                  : 'text-ink hover:bg-surface-sunken'
              )}
            >
              <Clock className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Kommen / Gehen (Tageszeit)</span>
            </button>
            {auftragsbuchungAktiv && (
              <button
                type="button"
                role="tab"
                aria-selected={modus === 'auftragsbezogen'}
                data-tour="auftrag-modus"
                data-testid="stempel-modus-auftragsbezogen"
                onClick={() => setModus('auftragsbezogen')}
                className={cn(
                  'flex min-h-[48px] items-center justify-center gap-2 rounded-md px-4 py-2.5 text-sm font-semibold transition-colors duration-150',
                  modus === 'auftragsbezogen'
                    ? 'bg-primary-600 text-white'
                    : 'text-ink hover:bg-surface-sunken'
                )}
              >
                <Briefcase className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>Auftragsbezogen (Auftrag starten)</span>
              </button>
            )}
          </div>
        </section>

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
