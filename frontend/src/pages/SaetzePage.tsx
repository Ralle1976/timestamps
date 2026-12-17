/**
 * SaetzePage (MS 4)
 * Admin-Bereich für temporale Sätze (Tarif-/Mitarbeiter-Stundensätze,
 * Zuschläge, Verrechnung), Vier-Augen-Freigaben und Soll-Ist-Nachkalkulation.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { MainLayout } from '../layouts';
import { AuditChangeHistoryPanel, BereichsHistorieButton } from '../components/audit';
import { BereichsLeitfaden, InlineAlert, Spinner } from '../components/common';
import {
  QualifikationenSection,
  StundensaetzeSection,
  ZuschlagVerrechnungSection,
  FreigabenSection,
  NachkalkulationSection,
  TarifStichtagPanel,
} from '../components/saetze';
import { fetchQualifikationen, getErrorMessage } from '../services';
import type { Qualifikation } from '../types';

type TabId = 'tarife' | 'stichtage' | 'stundensaetze' | 'zuschlaege' | 'freigaben' | 'nachkalkulation' | 'historie';

const TABS: { id: TabId; label: string }[] = [
  { id: 'tarife', label: 'Tarifgruppen' },
  { id: 'stichtage', label: 'Stichtage (ab …)' },
  { id: 'stundensaetze', label: 'Mitarbeiter-Stundensätze' },
  { id: 'zuschlaege', label: 'Zuschläge & Verrechnung' },
  { id: 'freigaben', label: 'Vier-Augen' },
  { id: 'nachkalkulation', label: 'Nachkalkulation' },
  { id: 'historie', label: 'Änderungshistorie' },
];

export const SaetzePage: React.FC = () => {
  const [tab, setTab] = useState<TabId>('tarife');
  const [qualifikationen, setQualifikationen] = useState<Qualifikation[]>([]);
  const [laedt, setLaedt] = useState(true);
  const [fehler, setFehler] = useState<string | null>(null);

  const laden = useCallback(async () => {
    setLaedt(true);
    setFehler(null);
    try {
      const daten = await fetchQualifikationen();
      setQualifikationen(daten);
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setLaedt(false);
    }
  }, []);

  useEffect(() => {
    void laden();
  }, [laden]);

  const qualisForZuschlaege = qualifikationen
    .filter((q) => q.is_active)
    .map((q) => ({ id: q.id, name: q.name }));

  return (
    <MainLayout>
      <div className="space-y-6">
        <div className="zr-schichtkante-akzent rounded-lg border border-ink-border bg-surface px-4 py-4 shadow-sm sm:px-5">
          <h1 className="text-2xl font-semibold tracking-tight text-ink sm:text-3xl">Sätze &amp; Controlling</h1>
          <p className="mt-1 text-sm text-ink-muted sm:text-base">
            Versionierte Sätze (gültig von/bis mit Grund), Vier-Augen-Freigaben für kritische
            Aktionen und Soll-Ist-Nachkalkulation mit historischen Sätzen.
          </p>
        </div>

        <BereichsLeitfaden
          kurzbeschreibung="Sätze gelten zeitabhängig (Gültig-ab/bis) — frühere Projekte behalten automatisch den damaligen Verrechnungs- oder Stundensatz."
          schritte={[
            'Tarifgruppen und Mitarbeiter-Stundensätze mit Begründung pflegen.',
            'Kritische Aktionen (z. B. 2FA-Reset oder Rückwirkung) im Tab „Vier-Augen“ durch eine zweite Person freigeben.',
            'Im Tab „Nachkalkulation“ reale Lohn- und Verrechnungssummen gegen Angebote abgleichen.',
          ]}
        />

        <BereichsHistorieButton bereich="saetze" label="Änderungshistorie Sätze & Qualifikationen" />

        {laedt && <Spinner size="lg" className="py-12" />}
        {fehler && (
          <InlineAlert variant="danger" actionLabel="Erneut versuchen" onAction={() => void laden()}>
            {fehler}
          </InlineAlert>
        )}

        {!laedt && !fehler && (
          <div role="tablist" aria-label="Sätze-Bereiche" className="flex gap-1 overflow-x-auto border-b border-ink-border">
            {TABS.map((t) => (
              <button
                key={t.id}
                type="button"
                role="tab"
                aria-selected={tab === t.id}
                onClick={() => setTab(t.id)}
                className={`min-h-[44px] shrink-0 whitespace-nowrap rounded-t-md px-3.5 py-2 text-sm font-medium transition-colors ${
                  tab === t.id
                    ? 'border-b-[3px] border-primary-600 bg-primary-50/50 text-primary-ink'
                    : 'text-ink-muted hover:text-ink'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
        )}

        {!laedt && !fehler && (
          <div role="tabpanel">
            {tab === 'tarife' && <QualifikationenSection qualifikationen={qualifikationen} onReload={() => void laden()} />}
            {tab === 'stichtage' && <TarifStichtagPanel qualifikationen={qualifikationen} />}
            {tab === 'stundensaetze' && <StundensaetzeSection />}
            {tab === 'zuschlaege' && <ZuschlagVerrechnungSection qualifikationen={qualisForZuschlaege} />}
            {tab === 'freigaben' && <FreigabenSection />}
            {tab === 'nachkalkulation' && <NachkalkulationSection />}
            {tab === 'historie' && <AuditChangeHistoryPanel title="Tarif- & Stichtags-Historie" />}
          </div>
        )}
      </div>
    </MainLayout>
  );
};
