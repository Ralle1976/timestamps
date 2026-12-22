/**
 * Spalten- und Gruppierungswahl des Wunschberichts. Reine Ansicht.
 *
 * Bei einer Gruppierung bilden die Gruppierungsspalten die Zeilen; daneben sind nur
 * Zusammenfassungen (Anzahl, Summen …) wählbar. Einfache Spalten sind dann gesperrt,
 * statt eine Ungültig-Meldung auszulösen, und die Auswahl kehrt zurück, sobald die
 * Gruppierung aufgehoben wird.
 */
import { Chip } from '../common';
import type { WunschberichtSpec, WunschberichtSpalteInfo } from '../../services/analyticsService';
import { MAX_GRUPPEN } from './wunschberichtUtils';

export interface WunschberichtAuswahlProps {
  spec: WunschberichtSpec;
  /** Spalten, die es in der gewählten Quelle gibt */
  angebot: WunschberichtSpalteInfo[];
  onSpec: (spec: WunschberichtSpec) => void;
}

function toggle(liste: string[], key: string): string[] {
  return liste.includes(key) ? liste.filter((teil) => teil !== key) : [...liste, key];
}

export function WunschberichtAuswahl({ spec, angebot, onSpec }: WunschberichtAuswahlProps) {
  const gruppiert = spec.gruppiere_nach.length > 0;
  const gruppenVoll = spec.gruppiere_nach.length >= MAX_GRUPPEN;

  return (
    <>
      <fieldset className="min-w-0">
        <legend className="text-sm font-medium text-ink">
          {`Spalten (${spec.spalten.length}/${angebot.length})`}
        </legend>
        <div className="mt-2 flex flex-wrap gap-2">
          {angebot.map((spalte) => (
            <Chip
              key={spalte.key}
              aktiv={spec.spalten.includes(spalte.key)}
              disabled={gruppiert && !spalte.aggregate}
              aria-label={spalte.label}
              onClick={() => onSpec({ ...spec, spalten: toggle(spec.spalten, spalte.key) })}
            >
              {spalte.aggregate && <span aria-hidden="true" className="me-1">Σ</span>}
              {spalte.label}
            </Chip>
          ))}
        </div>
        {gruppiert && (
          <p className="mt-2 text-xs text-ink-muted">
            Solange gruppiert wird, stehen die Gruppierungsspalten automatisch im Bericht –
            wählen Sie zusätzlich Zusammenfassungen (Σ).
          </p>
        )}
      </fieldset>

      <fieldset className="min-w-0">
        <legend className="text-sm font-medium text-ink">Gruppieren nach</legend>
        <p className="mb-2 text-xs text-ink-muted">
          Gleiche Werte werden zu einer Zeile zusammengefasst – zum Beispiel die Stunden je
          Mitarbeiter. Höchstens {MAX_GRUPPEN} Stufen.
        </p>
        <div className="flex flex-wrap gap-2">
          {angebot
            .filter((spalte) => !spalte.aggregate)
            .map((spalte) => {
              const aktiv = spec.gruppiere_nach.includes(spalte.key);
              return (
                <Chip
                  key={spalte.key}
                  aktiv={aktiv}
                  disabled={!aktiv && gruppenVoll}
                  aria-label={spalte.label}
                  onClick={() => onSpec({ ...spec, gruppiere_nach: toggle(spec.gruppiere_nach, spalte.key) })}
                >
                  {spalte.label}
                </Chip>
              );
            })}
        </div>
      </fieldset>
    </>
  );
}
