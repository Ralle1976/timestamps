/**
 * ListeAnsicht — Zeiteintraege chronologisch (neueste Tage zuerst),
 * gruppiert nach lokalem Kalendertag, mit Tagessumme.
 */

import React from 'react';
import { formatDate } from '../../utils';
import { bloeckeFuerTag, entryLocalDate, typLabel } from '../../utils/kalender';
import { TimeEntryRow } from '../time';
import type { ZeitEntry } from '../../types';

interface ListeAnsichtProps {
  entries: ZeitEntry[];
  von: string;
  bis: string;
}

function tagSumme(entries: ZeitEntry[]): { arbeit: number; pause: number } {
  const bloecke = bloeckeFuerTag(entries);
  const arbeit = bloecke
    .filter((b) => b.art === 'arbeit')
    .reduce((summe, b) => summe + (b.endeMin - b.startMin), 0);
  const pause = bloecke
    .filter((b) => b.art === 'pause')
    .reduce((summe, b) => summe + (b.endeMin - b.startMin), 0);
  return { arbeit, pause };
}

export const ListeAnsicht: React.FC<ListeAnsichtProps> = ({ entries, von, bis }) => {
  const gruppen = new Map<string, ZeitEntry[]>();
  for (const entry of entries) {
    const tag = entryLocalDate(entry.timestamp);
    if (tag < von || tag > bis) continue;
    gruppen.set(tag, [...(gruppen.get(tag) ?? []), entry]);
  }

  if (gruppen.size === 0) {
    return (
      <p className="py-8 text-center text-sm text-gray-500">
        Keine Einträge im Zeitraum {formatDate(von)} – {formatDate(bis)}.
      </p>
    );
  }

  return (
    <div className="space-y-6">
      {[...gruppen.keys()]
        .sort((a, b) => (a < b ? 1 : -1))
        .map((tag) => {
          const tagesEintraege = [...(gruppen.get(tag) ?? [])].sort(
            (a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime()
          );
          const summe = tagSumme(tagesEintraege);
          return (
            <section key={tag} aria-label={formatDate(tag)}>
              <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2 border-b border-gray-200 pb-1">
                <h3 className="text-sm font-semibold text-gray-900">{formatDate(tag)}</h3>
                <p className="text-xs text-gray-600">
                  Arbeit {Math.floor(summe.arbeit / 60)}:
                  {String(summe.arbeit % 60).padStart(2, '0')} h · Pause{' '}
                  {Math.floor(summe.pause / 60)}:
                  {String(summe.pause % 60).padStart(2, '0')} h · {tagesEintraege.length}{' '}
                  Stempel
                </p>
              </div>
              <div className="space-y-2">
                {tagesEintraege.map((entry) => (
                  <TimeEntryRow key={entry.id} entry={entry} />
                ))}
              </div>
              <p className="sr-only">
                Stempel des Tages: {tagesEintraege.map((e) => typLabel(e.typ)).join(', ')}
              </p>
            </section>
          );
        })}
    </div>
  );
};
