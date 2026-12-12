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
            className="rounded-lg border border-gray-200 bg-white p-3"
            aria-label={`Tag ${formatDate(tag)}`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h4 className="text-sm font-semibold text-gray-900">
                {formatDate(tag, 'EEEE, dd.MM.yyyy')}
              </h4>
              <div className="flex items-center gap-2">
                <StatusBadge status={zukunft ? 'zukunft' : uebersicht.status} kompakt />
                <span className="text-sm tabular-nums text-gray-700">
                  {formatStunden(uebersicht.nettoMinuten * 60)}
                </span>
              </div>
            </div>
            {tagesEntries.length === 0 ? (
              <p className="mt-1 text-sm text-gray-500">Keine Einträge an diesem Tag.</p>
            ) : (
              <ul className="mt-2 space-y-1 text-sm text-gray-700">
                {tagesEntries.map((entry) => (
                  <li key={entry.id} className="flex items-center justify-between gap-2">
                    <span>{typLabel(entry.typ)}</span>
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
