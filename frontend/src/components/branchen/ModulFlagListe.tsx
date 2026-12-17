/**
 * Modul-Schalter (MS 13)
 * Die neun Modul-Flags des Mandanten als Schalter - mit Kennzeichnung der
 * Ueberschreibungen. Presets steuern nur die Oberflaeche; die Backend-Routen
 * eines abgeschalteten Moduls bleiben erreichbar. Einzige Ausnahme: der
 * Live-Stempel - ohne „Stempeluhr" nimmt der Server keine Stempelungen an.
 */
import React from 'react';
import { RotateCcw } from 'lucide-react';
import { Button } from '../common';
import { cn } from '../../utils';
import type { ModuleFlags, ModulBeschreibung } from '../../types';

interface Props {
  module: ModulBeschreibung[];
  flags: ModuleFlags;
  ueberschrieben: Partial<ModuleFlags>;
  onToggle: (flag: keyof ModuleFlags, wert: boolean) => void;
  onReset: () => void;
  disabled?: boolean;
}

export const ModulFlagListe: React.FC<Props> = ({
  module,
  flags,
  ueberschrieben,
  onToggle,
  onReset,
  disabled = false,
}) => {
  const hatUeberschreibungen = Object.keys(ueberschrieben).length > 0;
  return (
    <div className="space-y-1">
      {module.map((eintrag) => {
        const aktiv = flags[eintrag.id];
        const abweichend = Object.prototype.hasOwnProperty.call(ueberschrieben, eintrag.id);
        return (
          <div
            key={eintrag.id}
            className="flex items-start justify-between gap-4 rounded-md border border-ink-border px-3 py-3"
          >
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-semibold text-ink">{eintrag.label}</span>
                {abweichend && (
                  <span className="rounded bg-amber-50 px-1.5 py-0.5 text-xs font-medium text-amber-800">
                    abweichend vom Preset
                  </span>
                )}
              </div>
              <p className="mt-0.5 text-sm text-ink-muted">{eintrag.beschreibung}</p>
            </div>
            <button
              type="button"
              role="switch"
              aria-checked={aktiv}
              aria-label={`${eintrag.label} ${aktiv ? 'abschalten' : 'einschalten'}`}
              disabled={disabled}
              onClick={() => onToggle(eintrag.id, !aktiv)}
              className={cn(
                'relative mt-1 h-6 w-11 shrink-0 rounded-full transition-colors duration-150 disabled:opacity-50',
                aktiv ? 'bg-primary-600' : 'bg-ink-border',
              )}
            >
              <span
                className={cn(
                  'absolute left-0 top-0.5 h-5 w-5 rounded-full bg-surface transition-transform duration-150',
                  aktiv ? 'translate-x-5' : 'translate-x-0.5',
                )}
              />
            </button>
          </div>
        );
      })}
      {hatUeberschreibungen && (
        <div className="flex justify-end pt-2">
          <Button variant="ghost" size="sm" onClick={onReset} disabled={disabled}>
            <RotateCcw className="mr-2 h-4 w-4" />
            Auf Preset zurücksetzen
          </Button>
        </div>
      )}
    </div>
  );
};
