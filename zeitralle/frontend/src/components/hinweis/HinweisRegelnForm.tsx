/**
 * HinweisRegelnForm (MS 13)
 * Die sieben Schwellen des Mahnwesens. Der Server prueft als Ganzes und nennt
 * das Feld im Fehler; die Bereiche hier sind nur die Bedienhilfe.
 */
import React, { useState } from 'react';
import { Button } from '../common';
import type { HinweisRegeln } from '../../types';

interface Feld {
  key: keyof HinweisRegeln;
  label: string;
  einheit: string;
  min: number;
  max?: number;
}

const FELDER: Feld[] = [
  { key: 'ausstempelung_stunden', label: 'Vergessene Ausstempelung ab', einheit: 'Std.', min: 1, max: 72 },
  { key: 'antrag_stunden', label: 'Offene Anträge ab', einheit: 'Std.', min: 1, max: 336 },
  { key: 'zertifikat_tage', label: 'Zertifikate vorlaufen', einheit: 'Tage', min: 1, max: 365 },
  { key: 'budget_warnung_prozent', label: 'Budget-Warnung bei', einheit: '%', min: 50, max: 99 },
  { key: 'budget_kritisch_prozent', label: 'Budget kritisch bei', einheit: '%', min: 81, max: 200 },
  { key: 'ampel_gelb_stunden', label: 'Konto gelb ab', einheit: 'Std.', min: 1 },
  { key: 'ampel_rot_stunden', label: 'Konto rot ab', einheit: 'Std.', min: 1 },
];

interface Props {
  regeln: HinweisRegeln;
  busy: boolean;
  onSpeichern: (regeln: HinweisRegeln) => void;
}

export const HinweisRegelnForm: React.FC<Props> = ({ regeln, busy, onSpeichern }) => {
  const [werte, setWerte] = useState<HinweisRegeln>(regeln);

  return (
    <div className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-2">
        {FELDER.map((feld) => (
          <label key={feld.key} className="block text-sm">
            <span className="font-medium text-gray-700">{feld.label}</span>
            <div className="mt-1 flex items-center gap-2">
              <input
                type="number"
                min={feld.min}
                max={feld.max}
                value={werte[feld.key]}
                onChange={(event) =>
                  setWerte({ ...werte, [feld.key]: Number(event.target.value) })
                }
                className="w-full rounded-md border border-gray-300 px-3 py-2"
              />
              <span className="shrink-0 text-xs text-gray-500">{feld.einheit}</span>
            </div>
          </label>
        ))}
      </div>
      <div className="flex justify-end">
        <Button size="sm" isLoading={busy} onClick={() => onSpeichern(werte)}>
          Regeln speichern
        </Button>
      </div>
    </div>
  );
};
