/**
 * PlanGrid — DESIGN.md v2
 * Schichtraster je (Datum, Gruppe) mit klarer Legende (Code + Bezeichnung + Uhrzeit,
 * nie nur Farbe), sticky Desktop-Tabelle und kompakter Mobil-Kartenansicht ohne
 * Horizontal-Overflow.
 */

import React from 'react';
import { ResizableMaximizeCanvas } from '../common';
import type { PlanResponse, SchichtDefinition } from '../../services/schichtplanService';
import { cn } from '../../utils';

const CODE_STYLES: Record<string, string> = {
  F: 'bg-amber-50 text-amber-900 border-amber-300',
  S: 'bg-primary-50 text-primary-900 border-primary-300',
  N: 'bg-stone-800 text-stone-50 border-stone-900',
  WE: 'bg-primary-50 text-primary-900 border-primary-300',
};

const CODE_LABELS: Record<string, string> = {
  F: 'Früh',
  S: 'Spät',
  N: 'Nacht',
  WE: 'Wochenende',
  FREI: 'Frei',
};

function cellStyle(code: string | null): string {
  if (!code || code === 'FREI') return 'bg-surface-sunken text-ink-muted border-ink-border';
  return CODE_STYLES[code] ?? 'bg-surface-sunken text-ink border-ink-strong';
}

function fmtTag(iso: string): string {
  const d = new Date(iso + 'T00:00:00');
  return new Intl.DateTimeFormat('de-DE', {
    weekday: 'short',
    day: '2-digit',
    month: '2-digit',
  }).format(d);
}

interface PlanGridProps {
  plan: PlanResponse;
  definitionen: SchichtDefinition[];
}

export const PlanGrid: React.FC<PlanGridProps> = ({ plan, definitionen }) => {
  const gruppen: string[] = [];
  for (const tag of plan.tage) {
    for (const zelle of tag.zellen) {
      if (!gruppen.includes(zelle.gruppe)) gruppen.push(zelle.gruppe);
    }
  }

  if (plan.tage.length === 0 || gruppen.length === 0) {
    return (
      <div className="rounded-lg border border-ink-border bg-surface p-6 text-sm text-ink-muted">
        Noch kein aktives Schichtraster im Zeitraum. Legen Sie im Tab{' '}
        <strong className="text-ink">Zyklen &amp; Stammdaten</strong> eine Vorlage und mindestens
        eine Gruppe an.
      </div>
    );
  }

  return (
    <ResizableMaximizeCanvas
      storageKey="schichtplan-grid"
      title="Schichtplan-Raster"
      subtitle={`${plan.tage.length} Tage · ${gruppen.length} Gruppen`}
      isPrimary
    >
      <div className="space-y-3">
        {/* Legende: immer Code + Text + Zeit (nie Farbe allein) */}
      <div
        className="flex flex-wrap items-center gap-2 rounded-lg border border-ink-border bg-surface px-3 py-2 text-xs"
        aria-label="Schichtlegende"
      >
        <span className="font-semibold text-ink">Legende:</span>
        {definitionen.length > 0
          ? definitionen.map((d) => (
              <span
                key={d.id}
                className={cn(
                  'inline-flex items-center gap-1.5 rounded border px-2 py-0.5 font-medium',
                  cellStyle(d.code)
                )}
              >
                <span className="font-semibold">{d.code}</span>
                <span>{d.name}</span>
                <span className="tabular-nums opacity-80">
                  {d.start_zeit.slice(0, 5)}–{d.ende_zeit.slice(0, 5)}
                </span>
              </span>
            ))
          : (['F', 'S', 'N', 'WE'] as const).map((code) => (
              <span
                key={code}
                className={cn(
                  'inline-flex items-center gap-1 rounded border px-2 py-0.5 font-medium',
                  cellStyle(code)
                )}
              >
                <span className="font-semibold">{code}</span>
                <span>{CODE_LABELS[code]}</span>
              </span>
            ))}
        <span className="inline-flex items-center gap-1 rounded border border-ink-border bg-surface-sunken px-2 py-0.5 font-medium text-ink-muted">
          <span className="font-semibold">FREI</span>
          <span>Ruhetag</span>
        </span>
      </div>

      {/* Mobil-Kartenansicht (< sm): kein Horizontal-Scroll */}
      <div className="space-y-2 sm:hidden">
        {plan.tage.map((tag) => {
          const overrideCodes = plan.zuordnungen
            .filter((z) => z.datum === tag.datum)
            .map((z) => definitionen.find((d) => d.id === z.schicht_definition_id)?.code)
            .filter(Boolean);
          return (
            <div
              key={tag.datum}
              className="zr-schichtkante-ruht rounded-lg border border-ink-border bg-surface p-3"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-semibold tabular-nums text-ink">
                  {fmtTag(tag.datum)}
                </span>
                {overrideCodes.length > 0 && (
                  <span className="rounded border border-primary-200 bg-primary-50 px-2 py-0.5 text-xs font-medium text-primary-800">
                    Ausnahme: {overrideCodes.join(', ')}
                  </span>
                )}
              </div>
              <div className="mt-2 grid grid-cols-2 gap-1.5">
                {gruppen.map((g) => {
                  const zelle = tag.zellen.find((z) => z.gruppe === g);
                  const code = zelle?.code ?? null;
                  return (
                    <div
                      key={g}
                      className="flex items-center justify-between rounded border border-ink-border bg-surface-canvas px-2.5 py-1.5 text-xs"
                    >
                      <span className="truncate font-medium text-ink-muted">Gruppe {g}</span>
                      <span
                        className={cn(
                          'rounded border px-2 py-0.5 font-semibold',
                          cellStyle(code)
                        )}
                      >
                        {code ?? '—'}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>

      {/* Desktop-Raster (>= sm) */}
      <div className="hidden overflow-x-auto rounded-lg border border-ink-border bg-surface sm:block">
        <table className="min-w-full border-collapse text-sm" role="grid">
          <thead>
            <tr className="border-b border-ink-border bg-surface-sunken">
              <th
                scope="col"
                className="sticky left-0 z-10 bg-surface-sunken px-3 py-2.5 text-left font-semibold text-ink"
              >
                Datum
              </th>
              {gruppen.map((g) => (
                <th
                  key={g}
                  scope="col"
                  className="px-3 py-2.5 text-center font-semibold text-ink"
                >
                  Gruppe {g}
                </th>
              ))}
              <th scope="col" className="px-3 py-2.5 text-right font-semibold text-ink">
                Ausnahmen
              </th>
            </tr>
          </thead>
          <tbody>
            {plan.tage.map((tag) => {
              const overrideCodes = plan.zuordnungen
                .filter((z) => z.datum === tag.datum)
                .map((z) => definitionen.find((d) => d.id === z.schicht_definition_id)?.code)
                .filter(Boolean);
              return (
                <tr key={tag.datum} className="border-t border-ink-border hover:bg-surface-canvas/70">
                  <td className="sticky left-0 bg-surface px-3 py-2 whitespace-nowrap font-medium tabular-nums text-ink">
                    {fmtTag(tag.datum)}
                  </td>
                  {gruppen.map((g) => {
                    const zelle = tag.zellen.find((z) => z.gruppe === g);
                    const code = zelle?.code ?? null;
                    const label = code ? CODE_LABELS[code] ?? code : 'Kein Zyklus';
                    return (
                      <td key={g} className="px-2 py-2 text-center">
                        <span
                          className={cn(
                            'inline-flex min-w-[4rem] items-center justify-center rounded border px-2 py-1 text-xs font-semibold',
                            cellStyle(code)
                          )}
                          title={
                            zelle?.quelle === 'vor_start'
                              ? 'Zyklus startet erst nach diesem Datum'
                              : zelle?.quelle === 'kein_zyklus'
                                ? 'Kein Zyklus zugeordnet'
                                : `${code}: ${label}`
                          }
                        >
                          {code ?? '—'}
                        </span>
                      </td>
                    );
                  })}
                  <td className="px-3 py-2 text-right text-xs text-ink-muted">
                    {overrideCodes.length > 0 ? (
                      <span className="rounded border border-primary-200 bg-primary-50 px-2 py-0.5 font-medium text-primary-800">
                        Override: {overrideCodes.join(', ')}
                      </span>
                    ) : (
                      '—'
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      </div>
    </ResizableMaximizeCanvas>
  );
};
