/**
 * MatrixZeilenKopf — die feste erste Zelle einer Zeile der AbwesenheitsMatrix:
 * Name, Etikett der Kolonne und die verbleibenden Urlaubstage.
 * Ausgelagert aus AbwesenheitsMatrix.tsx, damit die Komponente unter der
 * 500-Zeilen-Grenze bleibt.
 */
import React from 'react';
import { formatNumberDe } from '../../utils/numberFormat';

interface MatrixZeilenKopfProps {
  name: string;
  /** Haupt-Kolonne, sonst die Kolonnen des Zeitraums; ohne Kolonne `null`. */
  kolonneName: string | null;
  urlaubRestTage: number | null;
}

export const MatrixZeilenKopf: React.FC<MatrixZeilenKopfProps> = ({
  name,
  kolonneName,
  urlaubRestTage,
}) => (
  <th
    scope="row"
    className="sticky left-0 z-10 border-r border-ink-border bg-surface px-3 py-2 align-middle font-normal"
  >
    <div className="flex items-center justify-between gap-2">
      <div className="min-w-0">
        <div className="truncate font-semibold text-ink">{name}</div>
        <div className="truncate text-[11px] text-ink-muted" title={kolonneName ?? undefined}>
          {kolonneName ?? 'Verwaltung / ohne Kolonne'}
        </div>
      </div>
      {urlaubRestTage !== null && (
        <span
          title="Verbleibende Urlaubstage im Jahr"
          className="shrink-0 rounded border border-ink-border bg-surface-canvas px-1.5 py-0.5 text-[10px] font-semibold text-ink tabular-nums"
        >
          {formatNumberDe(urlaubRestTage)} T
        </span>
      )}
    </div>
  </th>
);
