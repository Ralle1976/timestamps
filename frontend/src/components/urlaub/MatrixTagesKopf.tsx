/**
 * MatrixTagesKopf — eine sticky Datumskopfzelle der AbwesenheitsMatrix.
 * Ausgelagert aus AbwesenheitsMatrix.tsx, damit die Komponente unter der
 * 500-Zeilen-Grenze bleibt.
 */
import React from 'react';
import { AlertTriangle } from 'lucide-react';
import { formatDate } from '../../utils';
import type { MatrixKollision } from '../../services/urlaubskontoService';
import { kopfZellenTon } from './matrixKopfTon';
import { WOCHENTAGE, parseIso } from './matrixZeitachse';

interface MatrixTagesKopfProps {
  tag: string;
  heuteIso: string;
  /** Bezeichnung des Feiertags, falls der Tag einer ist. */
  feiertag?: string;
  ferien: { bezeichnung: string } | null;
  kollisionen: MatrixKollision[];
}

export const MatrixTagesKopf: React.FC<MatrixTagesKopfProps> = ({
  tag,
  heuteIso,
  feiertag,
  ferien,
  kollisionen,
}) => {
  const d = parseIso(tag);
  const dow = d.getDay();
  const isWeekend = dow === 0 || dow === 6;
  const isHeute = tag === heuteIso;
  const hasKollision = kollisionen.length > 0;
  const tooltipParts = [
    `${WOCHENTAGE[dow]}, ${String(d.getDate()).padStart(2, '0')}.${String(d.getMonth() + 1).padStart(2, '0')}.${d.getFullYear()}`,
  ];
  if (feiertag) tooltipParts.push(`Feiertag: ${feiertag}`);
  if (ferien) tooltipParts.push(`Betriebsferien: ${ferien.bezeichnung}`);
  if (hasKollision) {
    tooltipParts.push(
      ...kollisionen.map(
        (k) => `Kollision ${k.kolonne_name}: ${k.mitarbeiter_namen.join(', ')}`
      )
    );
  }
  return (
    <th
      scope="col"
      title={tooltipParts.join(' · ')}
      className={`sticky top-0 z-10 min-w-[44px] border-b border-r border-ink-border/80 px-1 py-2 text-center font-medium tabular-nums ${kopfZellenTon(isHeute, isWeekend, hasKollision)}`}
    >
      <div className="text-[10px] font-medium leading-tight">
        {WOCHENTAGE[dow]}
      </div>
      <div className="text-xs font-semibold leading-tight">
        {String(d.getDate()).padStart(2, '0')}.{String(d.getMonth() + 1).padStart(2, '0')}
      </div>
      {hasKollision && (
        <div
          className="mt-0.5 inline-flex items-center justify-center gap-0.5 rounded bg-danger-600 px-1 py-0.5 text-[9px] font-bold leading-none text-[var(--zr-danger-contrast)]"
          aria-label={`Kollision am ${formatDate(tag)}`}
        >
          <AlertTriangle className="h-2.5 w-2.5" aria-hidden="true" />
          {kollisionen.reduce((acc, k) => acc + k.anzahl, 0)}
        </div>
      )}
      {!hasKollision && feiertag && (
        <div className="mt-0.5 truncate text-[9px] font-semibold text-warning-600">
          FT
        </div>
      )}
      {!hasKollision && !feiertag && ferien && (
        <div className="mt-0.5 truncate text-[9px] font-semibold text-ink-muted">
          BF
        </div>
      )}
    </th>
  );
};
