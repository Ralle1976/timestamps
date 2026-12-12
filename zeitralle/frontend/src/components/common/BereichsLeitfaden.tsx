/**
 * BereichsLeitfaden
 * Kompakte, aufklappbare Schritt-fuer-Schritt-Orientierung direkt im
 * jeweiligen Fachbereich („Wie funktioniert dieser Bereich?“), optional mit
 * direktem Link auf die Gesamthilfe.
 */
import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { BookOpen, ChevronDown, ChevronUp } from 'lucide-react';
import { cn } from '../../utils';

export interface BereichsLeitfadenProps {
  titel?: string;
  kurzbeschreibung: string;
  schritte: string[];
  defaultOffen?: boolean;
  hilfeAnchor?: string;
  className?: string;
}

export const BereichsLeitfaden: React.FC<BereichsLeitfadenProps> = ({
  titel = 'Wie funktioniert dieser Bereich?',
  kurzbeschreibung,
  schritte,
  defaultOffen = false,
  hilfeAnchor,
  className,
}) => {
  const [offen, setOffen] = useState(defaultOffen);

  return (
    <div
      className={cn(
        'rounded-lg border border-gray-200 bg-white px-4 py-2.5 text-sm',
        className,
      )}
    >
      <button
        type="button"
        onClick={() => setOffen((prev) => !prev)}
        aria-expanded={offen}
        className="flex w-full items-center justify-between gap-3 text-left font-medium text-gray-800 hover:text-blue-700"
      >
        <span className="inline-flex items-center gap-2">
          <BookOpen className="h-4 w-4 shrink-0 text-blue-600" aria-hidden="true" />
          <span>{titel}</span>
        </span>
        {offen ? (
          <ChevronUp className="h-4 w-4 shrink-0 text-gray-500" aria-hidden="true" />
        ) : (
          <ChevronDown className="h-4 w-4 shrink-0 text-gray-500" aria-hidden="true" />
        )}
      </button>

      {offen && (
        <div className="mt-2.5 space-y-2 border-t border-gray-100 pt-2.5 text-xs leading-relaxed text-gray-700">
          <p>{kurzbeschreibung}</p>
          <ol className="list-inside list-decimal space-y-1 text-gray-600">
            {schritte.map((schritt) => (
              <li key={schritt}>{schritt}</li>
            ))}
          </ol>
          <div>
            <Link
              to={hilfeAnchor ? `/hilfe#${encodeURIComponent(hilfeAnchor)}` : '/hilfe'}
              className="font-medium text-blue-600 hover:underline"
            >
              Ausführliche Anleitung in der Hilfe öffnen →
            </Link>
          </div>
        </div>
      )}
    </div>
  );
};
