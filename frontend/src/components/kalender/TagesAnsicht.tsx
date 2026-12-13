/**
 * TagesAnsicht — Tag fuer Tag durch den gewaehlten Zeitraum.
 *
 * Je Tag ein Abschnitt mit Status, Nettozeit und den Stempelungen des Tages.
 * Die Statuslogik kommt aus tagesStatus.ts, die Anzeige nutzt StatusBadge.
 */

import React, { useMemo } from 'react';
import { formatDate, formatTime } from '../../utils';
import {
  entryLocalDate,
  formatStunden,
  tageImZeitraum,
  toIsoDate,
  typLabel,
} from '../../utils/kalender';
import { StatusBadge } from './StatusBadge';
import { tagesUebersicht } from './tagesStatus';
import { TimezoneBadge } from '../time/TimezoneBadge';
import type { ZeitEntry } from '../../types';

interface TagesAnsichtProps {
  entries: ZeitEntry[];
  von: string;
  bis: string;
}

export const TagesAnsicht: React.FC<TagesAnsichtProps> = ({ entries, von, bis }) => {
  const heute = toIsoDate(new Date());

  const entriesByDay = useMemo(() => {
    const gruppe: Record<string, ZeitEntry[]> = {};
    entries.forEach((entry) => {
      const tag = entryLocalDate(entry.timestamp);
      gruppe[tag] = [...(gruppe[tag] ?? []), entry];
    });
    return gruppe;
  }, [entries]);

  const tage = useMemo(() => tageImZeitraum(von, bis), [von, bis]);

  return (
    <div className="space-y-3">
      {tage.map((tag) => {
        const tagesEntries = entriesByDay[tag] ?? [];
        const uebersicht = tagesUebersicht(tagesEntries);
        const zukunft = tagesEntries.length === 0 && tag > heute;
        return (
          <section
            key={tag}
            className="rounded-lg border border-ink-border bg-surface p-3"
            aria-label={`Tag ${formatDate(tag)}`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h4 className="text-sm font-semibold text-ink">
                {formatDate(tag, 'EEEE, dd.MM.yyyy')}
              </h4>
              <div className="flex items-center gap-2">
                <StatusBadge status={zukunft ? 'zukunft' : uebersicht.status} kompakt />
                <span className="text-sm tabular-nums text-ink">
                  {formatStunden(uebersicht.nettoMinuten * 60)}
                </span>
              </div>
            </div>
            {tagesEntries.length === 0 ? (
              <p className="mt-1 text-sm text-ink-muted">Keine Einträge an diesem Tag.</p>
            ) : (
              <ul className="mt-2 space-y-1 text-sm text-ink">
                {tagesEntries.map((entry) => (
                  <li key={entry.id} className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span>{typLabel(entry.typ)}</span>
                      <TimezoneBadge
                        timezone={entry.event_timezone}
                        timestamp={entry.timestamp}
                        compact
                      />
                    </div>
                    <span className="tabular-nums">{formatTime(entry.timestamp)}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        );
      })}
    </div>
  );
};
