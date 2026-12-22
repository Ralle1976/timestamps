/**
 * Auswahl des zu prüfenden offenen Antrags: ab `sm` ein natives Select, auf
 * schmalen Screens eine Liste mit umbrechendem Text, weil ein natives Select
 * lange Optionen dort ohne Auslassung abschneidet.
 */

import React from 'react';
import { Check } from 'lucide-react';
import { formatDate } from '../../utils';
import type { AntragResponse } from '../../types';
import { ANTRAG_TYP_LABELS } from './antragLabels';

interface AntragAuswahlProps {
  openRequests: AntragResponse[];
  value: string;
  onChange: (antragId: string) => void;
}

function antragKurzinfo(req: AntragResponse) {
  const statusHint = req.mitarbeiter_austrittsdatum
    ? `Austritt ${formatDate(req.mitarbeiter_austrittsdatum)}`
    : req.mitarbeiter_aktiv === false
      ? 'Inaktiv'
      : '';
  const name = req.mitarbeiter_name ?? 'Mitarbeiter';
  const typLabel = ANTRAG_TYP_LABELS[req.typ] ?? req.typ;
  const zeitraum = `${formatDate(req.von_datum)} – ${formatDate(req.bis_datum)}`;
  return {
    name,
    typLabel,
    zeitraum,
    optionText: `${name} · ${typLabel} (${zeitraum})${statusHint ? ` · ${statusHint}` : ''}${
      req.grund ? ` — ${req.grund}` : ''
    }`,
    hinweis: [statusHint, req.grund].filter(Boolean).join(' — '),
  };
}

export const AntragAuswahl: React.FC<AntragAuswahlProps> = ({ openRequests, value, onChange }) => (
  <>
    <ul className="space-y-2 sm:hidden" data-testid="approval-auswahl-liste" aria-label="Offene Anträge">
      {openRequests.map((req) => {
        const info = antragKurzinfo(req);
        const ausgewaehlt = req.id === value;
        return (
          <li key={req.id}>
            <button
              type="button"
              onClick={() => onChange(req.id)}
              aria-pressed={ausgewaehlt}
              className={`flex w-full items-center justify-between gap-3 rounded-md border px-3 py-2 text-left text-sm ${
                ausgewaehlt ? 'border-primary-ink bg-surface-canvas' : 'border-ink-border bg-surface'
              }`}
            >
              <span className="min-w-0">
                <span className="block font-medium text-ink">
                  {info.name} · {info.typLabel}
                </span>
                <span className="block tabular-nums text-xs text-ink-muted">{info.zeitraum}</span>
                {info.hinweis && (
                  <span className="block text-xs text-ink-muted">{info.hinweis}</span>
                )}
              </span>
              {ausgewaehlt && (
                <Check className="h-4 w-4 shrink-0 text-primary-ink" aria-hidden="true" />
              )}
            </button>
          </li>
        );
      })}
    </ul>

    <select
      id="approval-select"
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="hidden min-h-[44px] w-full rounded-md border border-ink-strong bg-surface px-3 py-2 text-sm text-ink sm:block"
    >
      {openRequests.map((req) => (
        <option key={req.id} value={req.id}>
          {antragKurzinfo(req).optionText}
        </option>
      ))}
    </select>
  </>
);
