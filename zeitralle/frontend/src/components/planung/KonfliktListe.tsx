/**
 * Planung: Konfliktliste (MS 9)
 * Blocker rot, Warnungen bernstein - Icon, Text und Datum, nie nur Farbe.
 */

import React from 'react';
import { cn } from '../../utils';
import type { Konflikt } from '../../types';
import { formatDate } from '../../utils';
import { GradIcon } from './Badges';

export const KonfliktListe: React.FC<{ konflikte: Konflikt[]; kompakt?: boolean }> = ({
  konflikte,
  kompakt = false,
}) => {
  if (konflikte.length === 0) return null;
  return (
    <ul className={cn('space-y-1', kompakt && 'text-xs')} aria-label="Konflikte">
      {konflikte.map((konflikt, index) => (
        <li
          key={`${konflikt.typ}-${konflikt.ressource_id ?? ''}-${konflikt.datum ?? ''}-${index}`}
          className={cn(
            'flex items-start gap-2 rounded-md border px-2 py-1.5',
            konflikt.grad === 'blockiert'
              ? 'border-red-200 bg-red-50 text-red-800'
              : 'border-amber-200 bg-amber-50 text-amber-800'
          )}
        >
          <GradIcon grad={konflikt.grad} className="mt-0.5 shrink-0" />
          <div className="min-w-0">
            <p className="leading-snug">{konflikt.meldung}</p>
            {konflikt.datum && (
              <p className="mt-0.5 text-[11px] opacity-75 tabular-nums">{formatDate(konflikt.datum)}</p>
            )}
          </div>
        </li>
      ))}
    </ul>
  );
};
