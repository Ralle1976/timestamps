/**
 * MonatsRaster — Monatsansicht als Kalenderraster.
 * Zeigt je Tag die Netto-Stunden und die Anzahl Stempel; Tage ausserhalb
 * des gewaehlten Zeitraums bleiben blass.
 */

import React from 'react';
import { ResizableMaximizeCanvas } from '../common';
import { cn } from '../../utils';
import {
  bloeckeFuerTag,
  toIsoDate,
  type MonatsRaster as MonatsRasterTyp,
} from '../../utils/kalender';
import type { ZeitEntry } from '../../types';

const WOCHENTAGE = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'];

interface MonatsRasterProps {
  monate: MonatsRasterTyp[];
  entriesByDay: Record<string, ZeitEntry[]>;
  von: string;
  bis: string;
  storageKey?: string;
  isPrimary?: boolean;
}

function nettoStunden(entries: ZeitEntry[]): number {
  const bloecke = bloeckeFuerTag(entries).filter((b) => b.art === 'arbeit');
  const minuten = bloecke.reduce((summe, b) => summe + (b.endeMin - b.startMin), 0);
  return minuten / 60;
}

export const MonatsRaster: React.FC<MonatsRasterProps> = ({
  monate,
  entriesByDay,
  von,
  bis,
  storageKey = 'kalender-monatsraster',
  isPrimary = true,
}) => {
  const heuteIso = toIsoDate(new Date());

  return (
    <ResizableMaximizeCanvas
      storageKey={storageKey}
      title="Monatsraster"
      subtitle={`${von} bis ${bis}`}
      isPrimary={isPrimary}
    >
      <div className="space-y-8">
      {monate.map((monat) => {
        const monatsTage = monat.wochen.flat().filter((tag): tag is Date => tag !== null);
        return (
        <section key={`${monat.jahr}-${monat.monat}`} aria-label={monat.label}>
          <h3 className="mb-2 text-sm font-semibold text-ink">{monat.label}</h3>

          {/* Mobile Fallback (< 720 px): Kompakte Tagesliste ohne Horizontal-Overflow */}
          <div className="space-y-1.5 min-[720px]:hidden" data-testid={`monatsraster-mobil-${monat.jahr}-${monat.monat}`}>
            {monatsTage.map((tag) => {
              const iso = toIsoDate(tag);
              const ausserhalb = iso < von || iso > bis;
              const entries = entriesByDay[iso] ?? [];
              const stunden = nettoStunden(entries);
              const istHeute = iso === heuteIso;
              const wochentag = WOCHENTAGE[tag.getDay() === 0 ? 6 : tag.getDay() - 1];
              return (
                <div
                  key={iso}
                  className={cn(
                    'flex items-center justify-between gap-2 rounded-md border px-2.5 py-2 text-xs',
                    istHeute ? 'border-primary-400 bg-primary-50/60' : 'border-ink-border bg-surface',
                    ausserhalb && 'opacity-45',
                  )}
                >
                  <span className={cn('font-semibold', istHeute ? 'text-primary-ink' : 'text-ink')}>
                    {wochentag} {tag.getDate()}.{String(tag.getMonth() + 1).padStart(2, '0')}.
                  </span>
                  {entries.length > 0 ? (
                    <span className="tabular-nums text-ink">
                      {stunden.toFixed(2).replace('.', ',')} h · {entries.length} Stempel
                    </span>
                  ) : (
                    <span className="text-ink-muted">
                      {ausserhalb ? 'außerhalb' : 'keine Stempel'}
                    </span>
                  )}
                </div>
              );
            })}
          </div>

          <div className="hidden overflow-x-auto min-[720px]:block">
            <div className="min-w-[560px]">
              <div className="grid grid-cols-7 gap-px border-b border-ink-border pb-1">
                {WOCHENTAGE.map((tag) => (
                  <div
                    key={tag}
                    className="text-center text-xs font-medium uppercase tracking-wide text-ink-muted"
                  >
                    {tag}
                  </div>
                ))}
              </div>
              <div className="grid grid-cols-7 gap-px">
                {monat.wochen.flat().map((tag, index) => {
                  if (tag === null) {
                    return (
                      <div
                        key={`leer-${index}`}
                        className="min-h-[72px] rounded bg-surface-sunken/40"
                        aria-hidden
                      />
                    );
                  }
                  const iso = toIsoDate(tag);
                  const ausserhalb = iso < von || iso > bis;
                  const entries = entriesByDay[iso] ?? [];
                  const stunden = nettoStunden(entries);
                  const istHeute = iso === heuteIso;
                  const istWochenende = tag.getDay() === 0 || tag.getDay() === 6;
                  return (
                    <div
                      key={iso}
                      className={cn(
                        'min-h-[72px] rounded border p-1.5',
                        istHeute
                          ? 'border-primary-300 bg-primary-50'
                          : 'border-ink-border bg-surface',
                        ausserhalb && 'opacity-40',
                        !istHeute && istWochenende && 'bg-surface-sunken'
                      )}
                    >
                      <div className="flex items-center justify-between">
                        <span
                          className={cn(
                            'text-xs font-semibold',
                            istHeute ? 'text-primary-ink' : 'text-ink'
                          )}
                        >
                          {tag.getDate()}.
                        </span>
                        {entries.length > 0 && (
                          <span className="rounded bg-surface-sunken px-1 text-[10px] font-medium text-ink-muted">
                            {entries.length} Stempel
                          </span>
                        )}
                      </div>
                      {entries.length > 0 ? (
                        <>
                          <div className="mt-1 text-xs font-medium text-ink">
                            {stunden.toFixed(2).replace('.', ',')} h
                          </div>
                          <div className="mt-1 flex flex-wrap gap-0.5" aria-hidden>
                            {entries.slice(0, 4).map((entry) => (
                              <span
                                key={entry.id}
                                className={cn(
                                  'h-1.5 w-1.5 rounded-full',
                                  entry.typ === 'kommen' && 'bg-green-600',
                                  entry.typ === 'gehen' && 'bg-red-500',
                                  entry.typ === 'pause_start' && 'bg-amber-500',
                                  entry.typ === 'pause_ende' && 'bg-primary-500',
                                  entry.typ === 'dienstgang' && 'bg-violet-500'
                                )}
                              />
                            ))}
                          </div>
                        </>
                      ) : (
                        <div className="mt-1 text-[10px] text-ink-muted">
                          {ausserhalb ? 'außerhalb' : istWochenende ? 'Wochenende' : 'keine Stempel'}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </section>
        );
      })}
      </div>
    </ResizableMaximizeCanvas>
  );
};
