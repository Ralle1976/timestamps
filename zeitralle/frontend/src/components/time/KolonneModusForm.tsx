/**
 * KolonneModusForm Component (MS 2)
 * Buchungsmodus (Einzelbuchung / Kolonne / Multikolonne) mit Kolonnen-Auswahl.
 * Bei "Kolonne" werden Mitglieder individuell ab-/gewählt; bei
 * "Multikolonne" bucht das Backend alle Mitglieder (belegte überspringen).
 */

import React from 'react';
import { cn } from '../../utils';
import type { BuchungsModus, KolonneMember, KolonneResponse } from '../../types';

/** Mitglieder kommen locker gemappt zurück — eindeutiger Key pro Person. */
function kolonnenMitgliedId(m: KolonneMember): string {
  return m.mitarbeiter_id ?? m.id ?? '';
}

interface KolonneModusFormProps {
  modus: BuchungsModus;
  onModusChange: (m: BuchungsModus) => void;
  kolonnen: KolonneResponse[];
  kolonneId: string;
  onKolonneChange: (id: string) => void;
  mitglieder: KolonneMember[];
  selectedMitglieder: Set<string>;
  onToggleMitglied: (id: string) => void;
  disabled?: boolean;
}

const MODI: { wert: BuchungsModus; label: string }[] = [
  { wert: 'einzelbuchung', label: 'Einzelbuchung' },
  { wert: 'kolonne', label: 'Kolonne' },
  { wert: 'multikolonne', label: 'Multikolonne' },
];

export const KolonneModusForm: React.FC<KolonneModusFormProps> = ({
  modus,
  onModusChange,
  kolonnen,
  kolonneId,
  onKolonneChange,
  mitglieder,
  selectedMitglieder,
  onToggleMitglied,
  disabled = false,
}) => {
  return (
    <div>
      <div className="flex flex-wrap gap-2" role="group" aria-label="Buchungsmodus">
        {MODI.map(({ wert, label }) => (
          <button
            key={wert}
            type="button"
            onClick={() => onModusChange(wert)}
            disabled={disabled}
            aria-pressed={modus === wert}
            className={cn(
              'min-h-[44px] rounded-md px-3 py-2 text-sm font-medium transition-colors duration-150',
              modus === wert
                ? 'bg-blue-600 text-white hover:bg-blue-700'
                : 'bg-gray-100 text-gray-700 hover:bg-gray-200',
              disabled && 'cursor-not-allowed opacity-50'
            )}
          >
            {label}
          </button>
        ))}
      </div>

      {modus !== 'einzelbuchung' && (
        <div className="mt-3">
          <label htmlFor="kolonne-select" className="block text-sm font-medium text-gray-700">
            Kolonne <span className="text-red-500">*</span>
          </label>
          <select
            id="kolonne-select"
            value={kolonneId}
            onChange={(e) => onKolonneChange(e.target.value)}
            disabled={disabled}
            className="mt-1 w-full max-w-xs rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
          >
            <option value="">Kolonne wählen…</option>
            {kolonnen.map((k) => (
              <option key={k.id} value={k.id}>
                {k.name}
              </option>
            ))}
          </select>

          {modus === 'kolonne' && kolonneId && (
            <div className="mt-2">
              {mitglieder.length === 0 ? (
                <p className="text-xs text-gray-500">
                  Diese Kolonne hat keine Mitglieder.
                </p>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {mitglieder.map((m) => {
                    const id = kolonnenMitgliedId(m);
                    if (!id) return null;
                    return (
                      <label
                        key={id}
                        className={cn(
                          'inline-flex min-h-[44px] cursor-pointer items-center gap-2 rounded-full border px-3 py-1.5 text-sm transition-colors duration-150',
                          selectedMitglieder.has(id)
                            ? 'border-blue-600 bg-blue-50 text-blue-700'
                            : 'border-gray-300 bg-white text-gray-600 hover:bg-gray-50'
                        )}
                      >
                        <input
                          type="checkbox"
                          className="h-4 w-4"
                          checked={selectedMitglieder.has(id)}
                          onChange={() => onToggleMitglied(id)}
                        />
                        <span className="truncate">{m.name ?? m.email ?? id}</span>
                      </label>
                    );
                  })}
                </div>
              )}
              <p className="mt-1 text-xs text-gray-500">
                Nicht angehakte Mitglieder werden für diesen Start nicht gebucht.
              </p>
            </div>
          )}

          {modus === 'multikolonne' && (
            <p className="mt-2 max-w-md text-xs text-gray-500">
              Es werden alle Kolonnen-Mitglieder gebucht; Mitarbeiter mit offener oder
              überlappender Buchung werden übersprungen (kein Konflikt-Abbruch).
            </p>
          )}
        </div>
      )}
    </div>
  );
};
