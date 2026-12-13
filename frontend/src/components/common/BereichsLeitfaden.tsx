/**
 * BereichsLeitfaden
 * Kompakte, aufklappbare Schritt-fuer-Schritt-Orientierung direkt im
 * jeweiligen Fachbereich („Wie funktioniert dieser Bereich?“), optional mit
 * direktem Link auf die Gesamthilfe.
 */
import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { BookOpen, ChevronDown, ChevronUp } from 'lucide-react';
import { useI18n } from '../../i18n';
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
  titel,
  kurzbeschreibung,
  schritte,
  defaultOffen = false,
  hilfeAnchor,
  className,
}) => {
  const [offen, setOffen] = useState(defaultOffen);
  const { t } = useI18n();
  const resolvedTitle = titel ?? t('cockpit.guide.title');

  return (
    <div
      className={cn(
        'rounded-lg border border-ink-border bg-surface px-4 py-2.5 text-sm',
        className,
      )}
    >
      <button
        type="button"
        onClick={() => setOffen((prev) => !prev)}
        aria-expanded={offen}
        className="flex w-full items-center justify-between gap-3 text-start font-medium text-ink hover:text-primary-700"
      >
        <span className="inline-flex items-center gap-2">
          <BookOpen className="h-4 w-4 shrink-0 text-primary-600" aria-hidden="true" />
          <span>{resolvedTitle}</span>
        </span>
        {offen ? (
          <ChevronUp className="h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
        ) : (
          <ChevronDown className="h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
        )}
      </button>

      {offen && (
        <div className="mt-2.5 space-y-2 border-t border-ink-border/70 pt-2.5 text-xs leading-relaxed text-ink">
          <p>{kurzbeschreibung}</p>
          <ol className="list-inside list-decimal space-y-1 text-ink-muted">
            {schritte.map((schritt) => (
              <li key={schritt}>{schritt}</li>
            ))}
          </ol>
          <div>
            <Link
              to={hilfeAnchor ? `/hilfe#${encodeURIComponent(hilfeAnchor)}` : '/hilfe'}
              className="font-medium text-primary-600 hover:underline"
            >
              {t('cockpit.guide.openHelp')}
            </Link>
          </div>
        </div>
      )}
    </div>
  );
};
