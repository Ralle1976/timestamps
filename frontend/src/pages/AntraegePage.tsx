/**
 * AntraegePage
 * Anträge (Urlaub) und Krankmeldungen (Anzeige, §5 EFZG):
 * Formulare, eigene Liste mit Status-Badges inkl. 'angezeigt',
 * Genehmigung für Admins/Kolonnenführer.
 */

import React, { useState } from 'react';
import { MainLayout } from '../layouts';
import { BereichsHistorieButton } from '../components/audit';
import { BereichsLeitfaden } from '../components/common';
import { ScenarioPickerLauncher } from '../components/hilfe';
import { AntragApprovalPanel, AntragCreateForm, AntragList } from '../components/antrag';
import { NachbearbeitungCard } from '../components/antraege/NachbearbeitungCard';
import { useAuth } from '../hooks';

export const AntraegePage: React.FC = () => {
  const { isAdmin, isKolonnenführer } = useAuth();
  const [tab, setTab] = useState<'urlaub' | 'nachbearbeitung'>('urlaub');

  return (
    <MainLayout>
      <div className="space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
              Anträge &amp; Nachbearbeitung
            </h1>
            <p className="mt-1 text-sm text-ink-muted sm:text-base">
              Urlaubsanträge, Krankmeldungen (§5 EFZG) und nachträgliche Zeit-/Pausenkorrekturen
            </p>
          </div>
          <ScenarioPickerLauncher variant="compact" initialCategory="zeiterfassung" buttonLabel="Assistent" />
        </div>

        <div className="flex flex-wrap gap-2 border-b border-ink-border pb-2" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'urlaub'}
            data-testid="tab-urlaub-abwesenheit"
            onClick={() => setTab('urlaub')}
            className={`min-h-[44px] rounded-md px-4 py-2 text-sm font-medium transition-colors ${
              tab === 'urlaub'
                ? 'bg-primary-600 text-primary-contrast'
                : 'bg-surface text-ink hover:bg-surface-sunken'
            }`}
          >
            Urlaub / Abwesenheit
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'nachbearbeitung'}
            data-testid="tab-zeit-nachbearbeiten"
            onClick={() => setTab('nachbearbeitung')}
            className={`min-h-[44px] rounded-md px-4 py-2 text-sm font-medium transition-colors ${
              tab === 'nachbearbeitung'
                ? 'bg-primary-600 text-primary-contrast'
                : 'bg-surface text-ink hover:bg-surface-sunken'
            }`}
          >
            Zeit / Pause nachbearbeiten
          </button>
        </div>

        {tab === 'urlaub' ? (
          <>
            <div className="grid grid-cols-1 gap-8 lg:grid-cols-2">
              <AntragCreateForm />
              <AntragList />
            </div>

            {(isAdmin || isKolonnenführer) && <AntragApprovalPanel />}

            <BereichsLeitfaden
              kurzbeschreibung="Urlaubsanträge werden vom Teamleiter/Admin genehmigt; Krankmeldungen gelten rechtlich als Anzeige (§5 EFZG) und zählen sofort als gemeldet."
              schritte={[
                'Art („Urlaub“, „Krankmeldung“, „Sonderurlaub“) und Zeitraum auswählen.',
                'Ein Tag kann nur einmal abwesend sein: Liegt auf den gewählten Tagen schon eine eigene Abwesenheit, wird die Anlage abgelehnt und nennt die Überschneidung.',
                'Anträge brauchen eine Beschäftigung: Für inaktive oder ausgeschiedene Mitarbeiter und für Tage vor dem Eintritt oder nach dem Austritt werden Anlage, Genehmigung und Gegenvorschlag abgelehnt und nennen den Grund. Krankmeldungen bleiben möglich.',
                'Bereits übergebene Anträge lassen sich vor der Entscheidung mit Begründung zurückziehen.',
                'Bereits genehmigte Anträge können mit Pflichtbegründung (mind. 5 Zeichen, GoBD-Historie) storniert werden — unter „Meine Anträge“ durch den Mitarbeiter oder unter „Antrag prüfen“ → „Genehmigte Anträge (Storno)“ durch den Admin. Die Urlaubstage werden sofort freigegeben und die Abwesenheit verschwindet aus Matrix, Kalender und Kollisionsprüfung.',
                'Vorgesetzte prüfen unter „Antrag prüfen“ Resturlaub, Beschäftigungsstatus (aktiv/ausgeschieden), Team-Kollisionen und eigene Überschneidungen und bestätigen vor der Genehmigung im Dialog.',
                'Sind die Tage bereits gebucht oder fehlt die Beschäftigung, ist die Genehmigung gesperrt („Genehmigung nicht möglich“): ablehnen oder Tage innerhalb der Beschäftigung als Gegenvorschlag anbieten.',
              ]}
            />
          </>
        ) : (
          <NachbearbeitungCard />
        )}

        <BereichsHistorieButton bereich="antraege" label="Änderungshistorie Anträge" />
      </div>
    </MainLayout>
  );
};
