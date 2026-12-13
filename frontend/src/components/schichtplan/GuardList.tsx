/**
 * GuardList
 * Rechtliche Schutz-Befunde (ArbZG §5/§6, TzBfG §12): Warnungen gelb,
 * HARD-Befunde rot. Erscheint nach Zuordnung/Tausch und im 422-Fehlerfall.
 */

import React from 'react';
import { AlertTriangle, ShieldAlert } from 'lucide-react';
import type { GuardErgebnis } from '../../services/schichtplanService';
import { cn } from '../../utils';

export const GuardList: React.FC<{ guards: GuardErgebnis[] }> = ({ guards }) => {
  if (guards.length === 0) return null;
  return (
    <ul className="space-y-2" aria-label="Schutz-Prüfungen">
      {guards.map((g, i) => {
        const hard = g.ebene === 'hard';
        return (
          <li
            key={i}
            className={cn(
              'flex items-start gap-2 rounded-lg p-3 text-sm',
              hard ? 'bg-red-50 text-red-800' : 'bg-amber-50 text-amber-800',
            )}
          >
            {hard ? (
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
            ) : (
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            )}
            <div>
              <p className="font-medium">{g.regel}</p>
              <p>{g.text}</p>
            </div>
          </li>
        );
      })}
    </ul>
  );
};
