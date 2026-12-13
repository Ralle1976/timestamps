/**
 * Ressourcen-Stammdaten: Qualifikationskatalog (MS 9)
 * Kurzcode, Bezeichnung, Aktivstatus — Codes sind je Mandant eindeutig.
 */

import React, { useState } from 'react';
import { Button } from '../common';
import type { PlanQualifikation } from '../../types';
import { createPlanQualifikation, getErrorMessage, patchPlanQualifikation } from '../../services';

export interface QualifikationenKarteProps {
  qualifikationen: PlanQualifikation[];
  onGeaendert: () => void;
  onFehler: (meldung: string | null) => void;
}

export const QualifikationenKarte: React.FC<QualifikationenKarteProps> = ({
  qualifikationen,
  onGeaendert,
  onFehler,
}) => {
  const [code, setCode] = useState('');
  const [bezeichnung, setBezeichnung] = useState('');
  const [arbeitet, setArbeitet] = useState(false);

  const anlegen = async () => {
    if (!code.trim() || !bezeichnung.trim()) {
      onFehler('Bitte Code und Bezeichnung angeben.');
      return;
    }
    setArbeitet(true);
    onFehler(null);
    try {
      await createPlanQualifikation({ code: code.trim(), bezeichnung: bezeichnung.trim() });
      setCode('');
      setBezeichnung('');
      onGeaendert();
    } catch (error) {
      onFehler(getErrorMessage(error));
    } finally {
      setArbeitet(false);
    }
  };

  const umschalten = async (qualifikation: PlanQualifikation) => {
    try {
      await patchPlanQualifikation(qualifikation.id, { ist_aktiv: !qualifikation.ist_aktiv });
      onGeaendert();
    } catch (error) {
      onFehler(getErrorMessage(error));
    }
  };

  return (
    <div className="space-y-2">
      <ul className="flex flex-wrap gap-1.5">
        {qualifikationen.map((qualifikation) => (
          <li key={qualifikation.id}>
            <button
              type="button"
              onClick={() => void umschalten(qualifikation)}
              title={qualifikation.ist_aktiv ? 'Aktiv — klicken zum Deaktivieren' : 'Inaktiv — klicken zum Aktivieren'}
              className={`rounded-md border px-2 py-1 text-xs transition-colors duration-150 ${
                qualifikation.ist_aktiv
                  ? 'border-ink-border bg-surface text-ink hover:bg-surface-sunken'
                  : 'border-ink-border/70 bg-surface-sunken text-ink-muted line-through'
              }`}
            >
              <span className="font-mono text-[11px] text-ink-muted">{qualifikation.code}</span>{' '}
              {qualifikation.bezeichnung}
            </button>
          </li>
        ))}
        {qualifikationen.length === 0 && <li className="text-sm text-ink-muted">Noch keine Qualifikation.</li>}
      </ul>
      <div className="flex flex-wrap items-end gap-1.5">
        <label>
          <span className="block text-[11px] text-ink-muted">Code</span>
          <input
            value={code}
            onChange={(event) => setCode(event.target.value)}
            maxLength={50}
            placeholder="KMW"
            className="min-h-[36px] w-24 rounded-md border border-ink-border px-2 font-mono text-sm"
          />
        </label>
        <label className="flex-1">
          <span className="block text-[11px] text-ink-muted">Bezeichnung</span>
          <input
            value={bezeichnung}
            onChange={(event) => setBezeichnung(event.target.value)}
            maxLength={200}
            placeholder="Kranmaschinen-Wartungsschein"
            className="min-h-[36px] w-full rounded-md border border-ink-border px-2 text-sm"
          />
        </label>
        <Button size="sm" variant="secondary" onClick={() => void anlegen()} isLoading={arbeitet}>
          Qualifikation anlegen
        </Button>
      </div>
    </div>
  );
};
