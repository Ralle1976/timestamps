/**
 * IntegrationenPage
 * Backoffice fuer Lohn-Exporte (mit Festschreibung) und den Auftrags-
 * Import-Assistenten. Admin-only: beide Bereiche schreiben Stammdaten
 * bzw. buchen Lohnarten.
 */

import React, { useState } from 'react';
import { Plug } from 'lucide-react';
import { MainLayout } from '../layouts';
import { LohnExportPanel } from '../components/lohn-export';
import { OrdersImportPanel } from '../components/import';
import { cn } from '../utils';

type Tab = 'export' | 'import';

const TABS: Array<{ id: Tab; label: string; beschreibung: string }> = [
  {
    id: 'export',
    label: 'Lohn-Export',
    beschreibung: 'DATEV/DACH-Profile mit Festschreibung und Delta-Prüfung',
  },
  {
    id: 'import',
    label: 'Auftrags-Import',
    beschreibung: 'CSV/Excel einlesen, prüfen, festschreiben',
  },
];

export const IntegrationenPage: React.FC = () => {
  const [tab, setTab] = useState<Tab>('export');
  const aktiv = TABS.find((eintrag) => eintrag.id === tab) ?? TABS[0];

  return (
    <MainLayout>
      <div className="space-y-6">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold text-gray-900 sm:text-3xl">
            <Plug className="h-6 w-6 text-blue-600" aria-hidden="true" />
            Integrationen
          </h1>
          <p className="mt-1 text-sm text-gray-600 sm:text-base">
            Schnittstellen zur Buchhaltung und zu vorgelagerten Systemen — beides mit
            Prüfschritt vor dem Schreiben.
          </p>
        </div>

        <div
          className="flex flex-wrap gap-2 border-b border-gray-200"
          role="tablist"
          aria-label="Integrationsbereiche"
        >
          {TABS.map((eintrag) => (
            <button
              key={eintrag.id}
              type="button"
              role="tab"
              aria-selected={tab === eintrag.id}
              onClick={() => setTab(eintrag.id)}
              className={cn(
                'min-h-[44px] border-b-2 px-3 py-2 text-sm font-medium transition-colors duration-150',
                tab === eintrag.id
                  ? 'border-blue-600 text-blue-700'
                  : 'border-transparent text-gray-600 hover:border-gray-300 hover:text-gray-800'
              )}
            >
              {eintrag.label}
            </button>
          ))}
        </div>

        <p className="text-sm text-gray-600">{aktiv.beschreibung}</p>

        <div role="tabpanel" aria-label={aktiv.label}>
          {tab === 'export' ? <LohnExportPanel /> : <OrdersImportPanel />}
        </div>
      </div>
    </MainLayout>
  );
};
