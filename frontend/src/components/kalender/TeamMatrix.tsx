/**
 * TeamMatrix — Mitarbeiter (Zeilen) x Tage (Spalten) mit Status, Farbe,
 * Icon und Text, Fehlbuchungen, Export-Sperre und Legende.
 *
 * Die erste Spalte bleibt beim horizontalen Scrollen stehen; jede Zelle
 * traegt ihre Begruendung im title (Fehlbuchungen, Hinweise, Sperrgrund),
 * damit die Matrix nicht nur optisch lesbar ist.
 */

import React from 'react';
import { Link } from 'react-router-dom';
import { History } from 'lucide-react';
import { ResizableMaximizeCanvas } from '../common';
import { cn } from '../../utils';
import { formatStunden } from '../../utils/kalender';
import { StatusBadge } from './StatusBadge';
import type { MatrixStatus, MatrixTon, TeamMatrix as TeamMatrixTyp } from '../../types';

const TON_KLASSEN: Record<MatrixTon, string> = {
  gruen: 'bg-green-500',
  blau: 'bg-primary-500',
  orange: 'bg-amber-500',
  rot: 'bg-red-600',
  violett: 'bg-violet-500',
  grau: 'bg-ink-border',
};

interface TeamMatrixProps {
  matrix: TeamMatrixTyp;
  /** Optionale Filter-/Diagnoseleiste direkt im Matrix-Arbeitsbereich (bleibt im Vollbild aktiv). */
  topControls?: React.ReactNode;
  headerActions?: React.ReactNode;
  emptyText?: string;
}

function zellTitel(
  status: MatrixStatus,
  fehlbuchungen: string[],
  hinweise: string[],
  gesperrt: boolean,
  sperrGrund?: string | null
): string {
  const teile: string[] = [];
  if (fehlbuchungen.length > 0) teile.push(`Fehlbuchungen: ${fehlbuchungen.join('; ')}`);
  if (hinweise.length > 0) teile.push(`Hinweise: ${hinweise.join('; ')}`);
  if (gesperrt) teile.push(`Export gesperrt: ${sperrGrund ?? 'offener Korrekturantrag'}`);
  if (teile.length === 0) return status;
  return teile.join(' | ');
}

export const TeamMatrix: React.FC<TeamMatrixProps> = ({
  matrix,
  topControls,
  headerActions,
  emptyText = 'Keine aktiven Mitarbeiter im gewählten Zeitraum.',
}) => {
  return (
    <ResizableMaximizeCanvas
      storageKey="kalender-team-matrix"
      title="Team-Matrix"
      subtitle={`${matrix.mitarbeiter.length} Mitarbeiter · ${matrix.von_datum} bis ${matrix.bis_datum}`}
      headerActions={headerActions}
      isPrimary
    >
      <div className="space-y-4">
        {topControls}
        {matrix.mitarbeiter.length === 0 ? (
          <p className="py-8 text-center text-sm text-ink-muted">{emptyText}</p>
        ) : (
          <>
            <div className="overflow-x-auto rounded-lg border border-ink-border">
        <table className="min-w-full border-collapse text-sm">
          <caption className="sr-only">
            Team-Matrix: Status je Mitarbeiter und Tag von {matrix.von_datum} bis{' '}
            {matrix.bis_datum}
          </caption>
          <thead>
            <tr className="bg-surface-sunken">
              <th
                scope="col"
                className="sticky left-0 z-10 min-w-[180px] border-b border-r border-ink-border bg-surface-sunken px-3 py-2 text-left text-xs font-semibold uppercase tracking-wide text-ink-muted"
              >
                Mitarbeiter
              </th>
              {matrix.tage.map((tag) => (
                <th
                  key={tag.datum}
                  scope="col"
                  title={tag.feiertag ?? undefined}
                  className={cn(
                    'min-w-[64px] border-b border-ink-border px-1 py-2 text-center text-xs font-medium',
                    tag.ist_heute ? 'bg-primary-50 text-primary-700' : 'text-ink-muted',
                    tag.ist_feiertag && 'bg-violet-50 text-violet-800'
                  )}
                >
                  <div className="font-semibold">{tag.wochentag}</div>
                  <div className="tabular-nums">{tag.datum.slice(8)}.</div>
                  {tag.ist_feiertag && (
                    <span className="block truncate text-[10px] font-normal">Feiertag</span>
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {matrix.mitarbeiter.map((mitarbeiter) => (
              <tr key={mitarbeiter.id} className="odd:bg-surface even:bg-surface-sunken/50">
                <th
                  scope="row"
                  className="sticky left-0 z-10 border-b border-r border-ink-border bg-inherit px-3 py-2 text-left font-medium text-ink"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <div className="truncate">{mitarbeiter.name}</div>
                      {mitarbeiter.kolonne_name && (
                        <div className="truncate text-xs font-normal text-ink-muted">
                          {mitarbeiter.kolonne_name}
                        </div>
                      )}
                    </div>
                    <Link
                      to={`/audit?objekt=mitarbeiter&id=${mitarbeiter.id}`}
                      title={`Änderungshistorie von ${mitarbeiter.name}`}
                      className="inline-flex min-h-[44px] min-w-[44px] shrink-0 items-center justify-center rounded text-ink-muted hover:bg-surface-sunken hover:text-primary-700 focus:outline-none focus:ring-2 focus:ring-primary-500"
                    >
                      <History className="h-4 w-4" aria-hidden />
                      <span className="sr-only">Historie {mitarbeiter.name}</span>
                    </Link>
                  </div>
                </th>
                {matrix.tage.map((tag) => {
                  const zelle = mitarbeiter.tage[tag.datum];
                  if (!zelle) {
                    return (
                      <td
                        key={tag.datum}
                        className="border-b border-ink-border/70 px-1 py-2 text-center text-ink-muted"
                      >
                        —
                      </td>
                    );
                  }
                  return (
                    <td
                      key={tag.datum}
                      className={cn(
                        'border-b border-ink-border/70 px-1 py-2 text-center align-middle',
                        tag.ist_heute && 'bg-primary-50/40'
                      )}
                      title={zellTitel(
                        zelle.status,
                        zelle.fehlbuchungen,
                        zelle.hinweise,
                        zelle.export_gesperrt,
                        zelle.export_sperre_grund
                      )}
                    >
                      <StatusBadge
                        status={zelle.status}
                        kompakt
                        exportGesperrt={zelle.export_gesperrt}
                      />
                      {zelle.netto_stunden > 0 && (
                        <div className="mt-0.5 text-[10px] tabular-nums text-ink-muted">
                          {formatStunden(zelle.netto_stunden * 3600)}
                        </div>
                      )}
                      {zelle.fehlbuchungen.length > 0 && (
                        <div className="mt-0.5 text-[10px] font-medium text-red-700">
                          {zelle.fehlbuchungen.length} Fehlb.
                        </div>
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="flex flex-wrap gap-3 rounded-lg border border-ink-border bg-surface-sunken p-3">
        <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
          Legende
        </span>
        {Object.entries(matrix.legende).map(([status, eintrag]) => (
          <span key={status} className="inline-flex items-center gap-1.5 text-xs text-ink">
            <span
              className={cn('h-2.5 w-2.5 rounded-full', TON_KLASSEN[eintrag.ton])}
              aria-hidden
            />
            <span className="font-medium">{eintrag.label}</span>
            <span className="hidden text-ink-muted sm:inline">– {eintrag.beschreibung}</span>
          </span>
        ))}
      </div>
          </>
        )}
      </div>
    </ResizableMaximizeCanvas>
  );
};
