/**
 * ZellDetails — aufgeklappte Begruendung einer Team-Matrix-Zelle.
 *
 * Ersetzt auf Touch-Geraeten den title-Tooltip der Zelle: Status, Arbeitszeit,
 * Fehlbuchungen, Hinweise und Sperrgrund im Klartext. Der Block haftet beim
 * horizontalen Scrollen der Matrix links und ist nur so breit wie das
 * Sichtfenster, damit sein Text nie seitlich abgeschnitten wird.
 */

import React from 'react';
import { Lock, X } from 'lucide-react';
import { formatDate } from '../../utils';
import { formatStunden } from '../../utils/kalender';
import type { MatrixLegendeEintrag, MatrixTag, MatrixZelle } from '../../types';

interface ZellDetailsProps {
  /** id des Blocks, auf den die Zelle per aria-controls zeigt. */
  id: string;
  name: string;
  tag: MatrixTag;
  zelle: MatrixZelle;
  legende?: MatrixLegendeEintrag;
  onClose: () => void;
}

export const ZellDetails: React.FC<ZellDetailsProps> = ({
  id,
  name,
  tag,
  zelle,
  legende,
  onClose,
}) => {
  const gruppen = [
    { titel: 'Fehlbuchungen', werte: zelle.fehlbuchungen },
    { titel: 'Hinweise', werte: zelle.hinweise },
  ].filter((gruppe) => gruppe.werte.length > 0);
  const sperrgrund = zelle.export_gesperrt
    ? zelle.export_sperre_grund ?? 'offener Korrekturantrag'
    : null;

  return (
    <div
      id={id}
      data-testid="team-matrix-zell-details"
      className="sticky left-0 [max-width:100cqw] border-b border-ink-border bg-surface-sunken px-3 py-2 text-left text-xs text-ink"
    >
      <div className="flex items-center justify-between gap-3">
        <p className="min-w-0">
          <span className="font-semibold">{name}</span>
          <span className="text-ink-muted">
            {' · '}
            {/* Wochentag und Datum umbrechen nie auseinander. */}
            <span className="whitespace-nowrap">
              {tag.wochentag}, {formatDate(tag.datum, 'dd.MM.yyyy')}
            </span>
            {tag.feiertag && ` · Feiertag: ${tag.feiertag}`}
          </span>
        </p>
        <button
          type="button"
          onClick={onClose}
          className="inline-flex min-h-[44px] shrink-0 items-center gap-1.5 rounded border border-ink-border bg-surface px-2.5 font-medium text-ink transition-colors duration-150 hover:border-primary-300 hover:text-primary-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500"
        >
          <X className="h-4 w-4" aria-hidden />
          Details schließen
        </button>
      </div>

      <p className="mt-1">
        <span className="font-medium">Status: {legende?.label ?? zelle.status}</span>
        {legende?.beschreibung && (
          <span className="text-ink-muted"> – {legende.beschreibung}</span>
        )}
        {zelle.netto_stunden > 0 && (
          <span className="text-ink-muted">
            {' · '}
            <span className="tabular-nums">
              Arbeitszeit {formatStunden(zelle.netto_stunden * 3600)}
              {zelle.pausen_minuten > 0 && ` (Pause ${zelle.pausen_minuten} Min.)`}
            </span>
          </span>
        )}
      </p>

      {gruppen.map((gruppe) => (
        <div key={gruppe.titel} className="mt-1">
          <span className="font-medium">{gruppe.titel}:</span>
          <ul className="list-disc pl-5">
            {gruppe.werte.map((wert, index) => (
              <li key={`${gruppe.titel}-${index}`}>{wert}</li>
            ))}
          </ul>
        </div>
      ))}

      {sperrgrund && (
        <p className="mt-1 inline-flex items-center gap-1 rounded border border-warning-600/60 bg-warning-50 px-1.5 py-0.5 font-medium">
          <Lock className="h-3.5 w-3.5 shrink-0" aria-hidden />
          Export gesperrt: {sperrgrund}
        </p>
      )}

      {gruppen.length === 0 && !sperrgrund && (
        <p className="mt-1 text-ink-muted">
          Keine Fehlbuchungen, keine Hinweise, Export nicht gesperrt.
        </p>
      )}
    </div>
  );
};
