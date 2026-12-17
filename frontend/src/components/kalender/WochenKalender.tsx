/**
 * WochenKalender — Mo–So von links nach rechts, Zeit von oben nach unten.
 *
 * Zeitbloecke werden aus den Stempeln gepaart (kommen→gehen = Arbeit,
 * pause_start→pause_ende = Pause). Eine offene Schicht wird gestrichelt
 * bis jetzt gezeichnet. Der Zeitraum darf beliebig sein: die Seite rendert
 * je Woche einen Kalender, Tage ausserhalb des Zeitraums bleiben blass.
 */

import React from 'react';
import { ResizableMaximizeCanvas } from '../common';
import { cn, formatTime } from '../../utils';
import {
  bloeckeFuerTag,
  toIsoDate,
  type ZeitBlock,
} from '../../utils/kalender';
import type { ZeitEntry } from '../../types';

const WOCHENTAGE = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'];
const STUNDEN = [0, 3, 6, 9, 12, 15, 18, 21, 24];

const BLOCK_KLASSEN: Record<ZeitBlock['art'], string> = {
  arbeit: 'border-primary-600 bg-primary-600/80 text-primary-contrast',
  pause: 'border-amber-500 bg-amber-300/90 text-amber-950',
  offen: 'border-primary-600 border-dashed bg-primary-100 text-primary-ink',
};

interface WochenKalenderProps {
  tage: Date[];
  entriesByDay: Record<string, ZeitEntry[]>;
  von: string;
  bis: string;
  storageKey?: string;
  isPrimary?: boolean;
  'data-testid'?: string;
}

function blockLabel(block: ZeitBlock): string {
  const start = `${String(Math.floor(block.startMin / 60)).padStart(2, '0')}:${String(
    Math.floor(block.startMin % 60)
  ).padStart(2, '0')}`;
  const ende = `${String(Math.floor(block.endeMin / 60)).padStart(2, '0')}:${String(
    Math.floor(block.endeMin % 60)
  ).padStart(2, '0')}`;
  return `${block.label} ${start}–${ende}`;
}

export const WochenKalender: React.FC<WochenKalenderProps> = ({
  tage,
  entriesByDay,
  von,
  bis,
  storageKey,
  isPrimary = false,
  'data-testid': dataTestId,
}) => {
  const heuteIso = toIsoDate(new Date());
  const firstDayIso = tage[0] ? toIsoDate(tage[0]) : 'leer';
  const resolvedStorageKey = storageKey ?? `kalender-wochenkalender-${firstDayIso}`;

  return (
    <ResizableMaximizeCanvas
      storageKey={resolvedStorageKey}
      title="Wochenkalender"
      subtitle={`${von} bis ${bis}`}
      isPrimary={isPrimary}
      data-testid={dataTestId}
    >
      {/* Mobile Fallback (< 720 px): Tageskarten ohne erzwungenes Horizontal-Scrolling */}
      <div className="space-y-2 min-[720px]:hidden" data-testid={`wochenkalender-mobil-${firstDayIso}`}>
        {tage.map((tag, index) => {
          const iso = toIsoDate(tag);
          const ausserhalb = iso < von || iso > bis;
          const entries = entriesByDay[iso] ?? [];
          const bloecke = bloeckeFuerTag(entries);
          return (
            <div
              key={iso}
              className={cn(
                'rounded-lg border p-2.5',
                iso === heuteIso
                  ? 'border-primary-400 bg-primary-50/60'
                  : 'border-ink-border bg-surface',
                ausserhalb && 'opacity-50',
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-ink">
                  {WOCHENTAGE[index]} · {tag.getDate()}.{String(tag.getMonth() + 1).padStart(2, '0')}.
                </span>
                <span className="text-[11px] tabular-nums text-ink-muted">
                  {entries.length > 0 ? `${entries.length} Stempel` : 'keine Stempel'}
                </span>
              </div>
              {bloecke.length > 0 && (
                <ul className="mt-1.5 space-y-1">
                  {bloecke.map((block, bIdx) => (
                    <li
                      key={`${block.art}-${bIdx}-${block.startMin}`}
                      className={cn(
                        'rounded border px-2 py-1 text-xs font-medium',
                        BLOCK_KLASSEN[block.art],
                      )}
                    >
                      {blockLabel(block)}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          );
        })}
      </div>

      <div className="hidden overflow-x-auto min-[720px]:block">
      <div className="min-w-[720px]">
        {/* Kopfzeile */}
        <div className="grid grid-cols-[56px_repeat(7,minmax(0,1fr))] border-b border-ink-border">
          <div aria-hidden />
          {tage.map((tag, index) => {
            const iso = toIsoDate(tag);
            const ausserhalb = iso < von || iso > bis;
            return (
              <div
                key={iso}
                className={cn(
                  'border-l border-ink-border/70 px-2 py-2 text-center',
                  ausserhalb && 'bg-surface-sunken/60 text-ink-muted',
                  iso === heuteIso && 'bg-primary-50'
                )}
              >
                <div className="text-xs font-medium uppercase tracking-wide text-ink-muted">
                  {WOCHENTAGE[index]}
                </div>
                <div
                  className={cn(
                    'text-sm font-semibold',
                    iso === heuteIso ? 'text-primary-ink' : 'text-ink',
                    ausserhalb && 'text-ink-muted'
                  )}
                >
                  {tag.getDate()}.{String(tag.getMonth() + 1).padStart(2, '0')}.
                </div>
              </div>
            );
          })}
        </div>

        {/* Zeitraster */}
        <div className="grid grid-cols-[56px_repeat(7,minmax(0,1fr))]">
          <div className="relative h-[576px]" aria-hidden>
            {STUNDEN.map((stunde) => (
              <div
                key={stunde}
                className="absolute right-1 -translate-y-1/2 text-xs tabular-nums text-ink-muted"
                style={{ top: `${(stunde / 24) * 100}%` }}
              >
                {String(stunde).padStart(2, '0')}:00
              </div>
            ))}
          </div>

          {tage.map((tag) => {
            const iso = toIsoDate(tag);
            const ausserhalb = iso < von || iso > bis;
            const entries = entriesByDay[iso] ?? [];
            const bloecke = bloeckeFuerTag(entries);
            return (
              <div
                key={iso}
                className={cn(
                  'relative h-[576px] border-l border-ink-border/70',
                  ausserhalb ? 'bg-surface-sunken/60' : 'bg-surface',
                  iso === heuteIso && 'bg-primary-50/40'
                )}
                aria-label={`${WOCHENTAGE[tag.getDay() === 0 ? 6 : tag.getDay() - 1]}, ${iso}`}
              >
                {/* Stundenlinien */}
                {STUNDEN.map((stunde) => (
                  <div
                    key={stunde}
                    className="absolute inset-x-0 border-t border-ink-border/70"
                    style={{ top: `${(stunde / 24) * 100}%` }}
                    aria-hidden
                  />
                ))}
                {bloecke.map((block, index) => {
                  const top = (block.startMin / (24 * 60)) * 100;
                  const hoehe = Math.max(
                    ((block.endeMin - block.startMin) / (24 * 60)) * 100,
                    1.2
                  );
                  const label = blockLabel(block);
                  return (
                    <div
                      key={`${block.art}-${index}-${block.startMin}`}
                      title={label}
                      className={cn(
                        'absolute inset-x-1 overflow-hidden rounded border px-1 py-0.5 text-[10px] leading-tight shadow-sm',
                        BLOCK_KLASSEN[block.art]
                      )}
                      style={{ top: `${top}%`, height: `${hoehe}%` }}
                    >
                      {hoehe > 6 && <span className="block truncate font-medium">{label}</span>}
                      <span className="sr-only">{label}</span>
                    </div>
                  );
                })}
                {entries.length === 0 && !ausserhalb && (
                  <span className="absolute inset-x-0 top-1/2 -translate-y-1/2 text-center text-[10px] text-ink-muted">
                    keine Stempel
                  </span>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Textfassung fuer Screenreader (Farbe/Position allein reicht nicht) */}
      <div className="sr-only">
        {tage.map((tag) => {
          const iso = toIsoDate(tag);
          const entries = entriesByDay[iso] ?? [];
          if (entries.length === 0) return null;
          return (
            <div key={`sr-${iso}`}>
              {iso}:{' '}
              {entries
                .map((e) => `${e.typ} um ${formatTime(e.timestamp_gerundet || e.timestamp)}`)
                .join(', ')}
            </div>
          );
        })}
      </div>
      </div>
    </ResizableMaximizeCanvas>
  );
};
