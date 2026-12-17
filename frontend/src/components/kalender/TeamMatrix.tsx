/**
 * TeamMatrix — Mitarbeiter (Zeilen) x Tage (Spalten) mit Status, Farbe,
 * Icon und Text, Fehlbuchungen, Export-Sperre und Legende.
 *
 * Die erste Spalte bleibt beim horizontalen Scrollen stehen. Antippen oder
 * Klick einer Zelle klappt ihre Begruendung (Fehlbuchungen, Hinweise,
 * Sperrgrund) als Zeile unter dem Mitarbeiter auf — der title-Tooltip der
 * Zelle reicht nicht, weil es auf Touch-Geraeten kein Hover gibt.
 */

import React, { useId, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { History } from 'lucide-react';
import { ResizableMaximizeCanvas } from '../common';
import { cn, formatDate } from '../../utils';
import { ZellButton } from './ZellButton';
import { ZellDetails } from './ZellDetails';
import type { MatrixTon, TeamMatrix as TeamMatrixTyp } from '../../types';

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

export const TeamMatrix: React.FC<TeamMatrixProps> = ({
  matrix,
  topControls,
  headerActions,
  emptyText = 'Keine aktiven Mitarbeiter im gewählten Zeitraum.',
}) => {
  // Hoechstens eine aufgeklappte Detailzeile, damit die Matrix lesbar bleibt.
  const [fokus, setFokus] = useState<{ mitarbeiterId: string; datum: string } | null>(
    null,
  );
  const detailsId = useId();
  const zellButtonId = (mitarbeiterId: string, datum: string) =>
    `${detailsId}-zelle-${mitarbeiterId}-${datum}`;
  // Datum je Tag einmal formatieren statt in jeder Zelle bei jedem Rendern.
  const datumsLabels = useMemo(
    () =>
      Object.fromEntries(
        matrix.tage.map(
          (tag): [string, string] => [
            tag.datum,
            `${tag.wochentag} ${formatDate(tag.datum, 'dd.MM.yyyy')}`,
          ],
        ),
      ),
    [matrix.tage],
  );

  // Escape (Fokus liegt dann in der Matrix) schliesst den Block; preventDefault
  // haelt das Vollbild der Arbeitsflaeche offen, das ebenfalls auf Escape hoert.
  const handleEscape = (event: React.KeyboardEvent) => {
    if (event.key !== 'Escape' || !fokus) return;
    event.preventDefault();
    const imBlock = document
      .getElementById(detailsId)
      ?.contains(event.target as Node);
    setFokus(null);
    if (imBlock) document.getElementById(zellButtonId(fokus.mitarbeiterId, fokus.datum))?.focus();
  };

  const detailsSchliessen = (mitarbeiterId: string, datum: string) => {
    setFokus(null);
    document.getElementById(zellButtonId(mitarbeiterId, datum))?.focus();
  };

  return (
    <ResizableMaximizeCanvas
      storageKey="kalender-team-matrix"
      title="Team-Matrix"
      subtitle={`${matrix.mitarbeiter.length} Mitarbeiter · ${matrix.von_datum} bis ${matrix.bis_datum}`}
      headerActions={headerActions}
      isPrimary
    >
      <div className="min-w-0 w-full max-w-full space-y-4">
        {topControls}
        {matrix.mitarbeiter.length === 0 ? (
          <p className="py-8 text-center text-sm text-ink-muted">{emptyText}</p>
        ) : (
          <>
            <div
              className="relative w-full max-w-full min-w-0 overflow-x-auto rounded-lg border border-ink-border [container-type:inline-size]"
              onKeyDown={handleEscape}
            >
        <table className="min-w-full border-collapse text-sm">
          <caption className="sr-only">
            Team-Matrix: Status je Mitarbeiter und Tag von {matrix.von_datum} bis{' '}
            {matrix.bis_datum}
          </caption>
          <thead>
            <tr className="bg-surface-sunken">
              <th
                scope="col"
                className="sticky left-0 z-10 min-w-[132px] max-w-[164px] border-b border-r border-ink-border bg-surface-sunken px-2.5 py-2 text-left text-xs font-semibold uppercase tracking-wide text-ink-muted sm:min-w-[180px] sm:max-w-none sm:px-3"
              >
                Mitarbeiter
              </th>
              {matrix.tage.map((tag) => (
                <th
                  key={tag.datum}
                  scope="col"
                  title={tag.feiertag ?? undefined}
                  className={cn(
                    'min-w-[54px] border-b border-ink-border px-1 py-2 text-center text-xs font-medium sm:min-w-[64px]',
                    tag.ist_heute ? 'bg-primary-50 text-primary-ink' : 'text-ink-muted',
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
            {matrix.mitarbeiter.map((mitarbeiter, rowIdx) => {
              const rowBg = rowIdx % 2 === 0 ? 'bg-surface' : 'bg-surface-sunken';
              const detailTag =
                fokus?.mitarbeiterId === mitarbeiter.id
                  ? matrix.tage.find((tag) => tag.datum === fokus.datum)
                  : undefined;
              const detailZelle = detailTag
                ? mitarbeiter.tage[detailTag.datum]
                : undefined;
              return (
                <React.Fragment key={mitarbeiter.id}>
                  <tr className="odd:bg-surface even:bg-surface-sunken/50">
                    <th
                      scope="row"
                      className={cn(
                        'sticky left-0 z-10 min-w-[132px] max-w-[164px] border-b border-r border-ink-border px-2.5 py-2 text-left font-medium text-ink sm:min-w-[180px] sm:max-w-none sm:px-3',
                        rowBg
                      )}
                    >
                      <div className="flex items-center justify-between gap-1.5 sm:gap-2">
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
                          className="relative inline-flex min-h-[44px] min-w-[44px] shrink-0 items-center justify-center rounded text-ink-muted hover:bg-surface-sunken hover:text-primary-ink focus:outline-none focus:ring-2 focus:ring-primary-500"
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
                      const offen = Boolean(detailTag && detailTag.datum === tag.datum);
                      return (
                        <td
                          key={tag.datum}
                          className={cn(
                            'border-b border-ink-border/70 p-0 text-center align-middle',
                            tag.ist_heute && 'bg-primary-50/40'
                          )}
                        >
                          <ZellButton
                            id={zellButtonId(mitarbeiter.id, tag.datum)}
                            testId={`team-matrix-zelle-${mitarbeiter.id}-${tag.datum}`}
                            mitarbeiterName={mitarbeiter.name}
                            datumsLabel={datumsLabels[tag.datum]}
                            zelle={zelle}
                            legende={matrix.legende[zelle.status]}
                            offen={offen}
                            detailsId={detailsId}
                            onToggle={() =>
                              setFokus(
                                offen
                                  ? null
                                  : { mitarbeiterId: mitarbeiter.id, datum: tag.datum }
                              )
                            }
                          />
                        </td>
                      );
                    })}
                  </tr>
                  {detailTag && detailZelle && (
                    <tr>
                      <td colSpan={matrix.tage.length + 1} className="p-0">
                        <ZellDetails
                          id={detailsId}
                          name={mitarbeiter.name}
                          tag={detailTag}
                          zelle={detailZelle}
                          legende={matrix.legende[detailZelle.status]}
                          onClose={() =>
                            detailsSchliessen(mitarbeiter.id, detailTag.datum)
                          }
                        />
                      </td>
                    </tr>
                  )}
                </React.Fragment>
              );
            })}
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
