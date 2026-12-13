/**
 * Ressourcen-Details: Qualifikationen mit Ausstellungs- und Ablaufdatum (MS 9).
 */

import React, { useState } from 'react';
import { Trash2 } from 'lucide-react';
import { Button } from '../common';
import type { PlanQualifikation, RessourceDetail } from '../../types';
import {
  addRessourceQualifikation,
  getErrorMessage,
  removeRessourceQualifikation,
} from '../../services';
import { formatDate, istAbgelaufen } from '../../utils';

export interface RessourceQualifikationenPanelProps {
  detail: RessourceDetail;
  qualifikationen: PlanQualifikation[];
  onGeaendert: () => void;
  onFehler: (meldung: string | null) => void;
}

export const RessourceQualifikationenPanel: React.FC<RessourceQualifikationenPanelProps> = ({
  detail,
  qualifikationen,
  onGeaendert,
  onFehler,
}) => {
  const [qualifikationId, setQualifikationId] = useState('');
  const [gueltigBis, setGueltigBis] = useState('');
  const [arbeitet, setArbeitet] = useState(false);

  const hinzufuegen = async () => {
    if (!qualifikationId) return;
    setArbeitet(true);
    onFehler(null);
    try {
      await addRessourceQualifikation(detail.id, {
        qualifikation_id: qualifikationId,
        gueltig_bis: gueltigBis || null,
      });
      setQualifikationId('');
      setGueltigBis('');
      onGeaendert();
    } catch (error) {
      onFehler(getErrorMessage(error));
    } finally {
      setArbeitet(false);
    }
  };

  const entfernen = async (qualifikationIdWert: string) => {
    try {
      await removeRessourceQualifikation(detail.id, qualifikationIdWert);
      onGeaendert();
    } catch (error) {
      onFehler(getErrorMessage(error));
    }
  };

  const offene = qualifikationen.filter(
    (qualifikation) => !detail.qualifikationen.some((nachweis) => nachweis.qualifikation_id === qualifikation.id)
  );

  return (
    <div className="space-y-2">
      <ul className="divide-y divide-gray-100">
        {detail.qualifikationen.map((nachweis) => {
          const abgelaufen = istAbgelaufen(nachweis.gueltig_bis);
          return (
            <li key={nachweis.qualifikation_id} className="flex items-center justify-between gap-2 py-1.5 text-sm">
              <div className="min-w-0">
                <p className="truncate text-ink">
                  <span className="font-mono text-xs text-ink-muted">{nachweis.code}</span> {nachweis.bezeichnung}
                </p>
                <p className={abgelaufen ? 'text-[11px] text-red-700' : 'text-[11px] text-ink-muted'}>
                  {nachweis.gueltig_bis ? `gültig bis ${formatDate(nachweis.gueltig_bis)}` : 'unbefristet'}
                  {abgelaufen && ' · abgelaufen'}
                </p>
              </div>
              <button
                type="button"
                aria-label={`${nachweis.bezeichnung} entfernen`}
                onClick={() => void entfernen(nachweis.qualifikation_id)}
                className="rounded-md p-1.5 text-ink-muted hover:bg-red-50 hover:text-red-700"
              >
                <Trash2 className="h-4 w-4" aria-hidden="true" />
              </button>
            </li>
          );
        })}
        {detail.qualifikationen.length === 0 && <li className="py-1.5 text-sm text-ink-muted">Keine Nachweise.</li>}
      </ul>

      <div className="flex flex-wrap items-end gap-2">
        <label className="min-w-[160px] flex-1">
          <span className="text-[11px] text-ink-muted">Qualifikation</span>
          <select
            value={qualifikationId}
            onChange={(event) => setQualifikationId(event.target.value)}
            className="mt-0.5 min-h-[36px] w-full rounded-md border border-ink-border bg-surface px-2 text-sm"
          >
            <option value="">Auswählen…</option>
            {offene.map((qualifikation) => (
              <option key={qualifikation.id} value={qualifikation.id}>{qualifikation.code}</option>
            ))}
          </select>
        </label>
        <label>
          <span className="text-[11px] text-ink-muted">Gültig bis</span>
          <input
            type="date"
            value={gueltigBis}
            onChange={(event) => setGueltigBis(event.target.value)}
            className="mt-0.5 min-h-[36px] rounded-md border border-ink-border px-2 text-sm tabular-nums"
          />
        </label>
        <Button size="sm" variant="secondary" onClick={() => void hinzufuegen()} disabled={!qualifikationId} isLoading={arbeitet}>
          Zuweisen
        </Button>
      </div>
    </div>
  );
};
