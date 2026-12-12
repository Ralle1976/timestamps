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
import { cn } from '../../utils';
import { formatStunden } from '../../utils/kalender';
import { StatusBadge } from './StatusBadge';
import type { MatrixStatus, MatrixTon, TeamMatrix as TeamMatrixTyp } from '../../types';

const TON_KLASSEN: Record<MatrixTon, string> = {
  gruen: 'bg-green-500',
  blau: 'bg-blue-500',
  orange: 'bg-amber-500',
  rot: 'bg-red-600',
  violett: 'bg-violet-500',
  grau: 'bg-gray-300',
};

interface TeamMatrixProps {
  matrix: TeamMatrixTyp;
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

export const TeamMatrix: React.FC<TeamMatrixProps> = ({ matrix }) => {
  if (matrix.mitarbeiter.length === 0) {
    return (
      <p className="py-8 text-center text-sm text-gray-500">
        Keine aktiven Mitarbeiter im gewählten Zeitraum.
      </p>
    );
  }

  return (
    <div className="space-y-4">
      <div className="overflow-x-auto rounded-lg border border-gray-200">
        <table className="min-w-full border-collapse text-sm">
          <caption className="sr-only">
            Team-Matrix: Status je Mitarbeiter und Tag von {matrix.von_datum} bis{' '}
            {matrix.bis_datum}
          </caption>
          <thead>
            <tr className="bg-gray-50">
              <th
                scope="col"
                className="sticky left-0 z-10 min-w-[180px] border-b border-r border-gray-200 bg-gray-50 px-3 py-2 text-left text-xs font-semibold uppercase tracking-wide text-gray-600"
              >
                Mitarbeiter
              </th>
              {matrix.tage.map((tag) => (
                <th
                  key={tag.datum}
                  scope="col"
                  title={tag.feiertag ?? undefined}
                  className={cn(
                    'min-w-[64px] border-b border-gray-200 px-1 py-2 text-center text-xs font-medium',
                    tag.ist_heute ? 'bg-blue-50 text-blue-800' : 'text-gray-600',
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
              <tr key={mitarbeiter.id} className="odd:bg-white even:bg-gray-50/50">
                <th
                  scope="row"
                  className="sticky left-0 z-10 border-b border-r border-gray-200 bg-inherit px-3 py-2 text-left font-medium text-gray-900"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <div className="truncate">{mitarbeiter.name}</div>
                      {mitarbeiter.kolonne_name && (
                        <div className="truncate text-xs font-normal text-gray-500">
                          {mitarbeiter.kolonne_name}
                        </div>
                      )}
                    </div>
                    <Link
                      to={`/audit?objekt=mitarbeiter&id=${mitarbeiter.id}`}
                      title={`Änderungshistorie von ${mitarbeiter.name}`}
                      className="inline-flex min-h-[44px] min-w-[44px] shrink-0 items-center justify-center rounded text-gray-400 hover:bg-gray-100 hover:text-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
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
                        className="border-b border-gray-100 px-1 py-2 text-center text-gray-300"
                      >
                        —
                      </td>
                    );
                  }
                  return (
                    <td
                      key={tag.datum}
                      className={cn(
                        'border-b border-gray-100 px-1 py-2 text-center align-middle',
                        tag.ist_heute && 'bg-blue-50/40'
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
                        <div className="mt-0.5 text-[10px] tabular-nums text-gray-600">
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

      <div className="flex flex-wrap gap-3 rounded-lg border border-gray-200 bg-gray-50 p-3">
        <span className="text-xs font-semibold uppercase tracking-wide text-gray-600">
          Legende
        </span>
        {Object.entries(matrix.legende).map(([status, eintrag]) => (
          <span key={status} className="inline-flex items-center gap-1.5 text-xs text-gray-700">
            <span
              className={cn('h-2.5 w-2.5 rounded-full', TON_KLASSEN[eintrag.ton])}
              aria-hidden
            />
            <span className="font-medium">{eintrag.label}</span>
            <span className="hidden text-gray-500 sm:inline">– {eintrag.beschreibung}</span>
          </span>
        ))}
      </div>
    </div>
  );
};
