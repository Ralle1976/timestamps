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
  /** Eigener Inhalt unter den Schritten, z. B. eine Funktionsliste mit Sprüngen. */
  children?: React.ReactNode;
  /** Merkt den Zustand im Browser; ohne Schlüssel gilt bei jedem Laden defaultOffen. */
  speicherSchluessel?: string;
  className?: string;
}

export const BereichsLeitfaden: React.FC<BereichsLeitfadenProps> = ({
  titel,
  kurzbeschreibung,
  schritte,
  defaultOffen = false,
  hilfeAnchor,
  children,
  speicherSchluessel,
  className,
}) => {
  const [offen, setOffen] = useState(() => {
    try {
      if (speicherSchluessel) {
        const gespeichert = localStorage.getItem(speicherSchluessel);
        if (gespeichert === 'zu') return false;
        if (gespeichert === 'offen') return true;
        if (
          typeof window !== 'undefined' &&
          typeof window.matchMedia === 'function' &&
          window.matchMedia('(max-width: 767px)').matches
        ) {
          return false;
        }
        return true;
      }
      return defaultOffen;
    } catch {
      return defaultOffen;
    }
  });
  const { t } = useI18n();
  const resolvedTitle = titel ?? t('cockpit.guide.title');
  const klappen = () => {
    const neu = !offen;
    setOffen(neu);
    try {
      if (speicherSchluessel) localStorage.setItem(speicherSchluessel, neu ? 'offen' : 'zu');
    } catch {
      // Speicher gesperrt — die Einstellung gilt nur für diese Sitzung
    }
  };

  return (
    <div
      className={cn(
        'rounded-lg border border-ink-border bg-surface px-4 py-1 sm:py-1.5 text-sm',
        className,
      )}
    >
      <button
        type="button"
        onClick={klappen}
        aria-expanded={offen}
        className="flex min-h-[44px] sm:min-h-[32px] w-full items-center justify-between gap-3 py-1 text-start font-medium text-ink hover:text-primary-ink"
      >
        <span className="inline-flex items-center gap-2">
          <BookOpen className="h-4 w-4 shrink-0 text-primary-ink" aria-hidden="true" />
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
          {children}
          <div>
            <Link
              to={hilfeAnchor ? `/hilfe#${encodeURIComponent(hilfeAnchor)}` : '/hilfe'}
              className="inline-flex min-h-[44px] sm:min-h-[28px] items-center font-medium text-primary-ink hover:underline"
            >
              {t('cockpit.guide.openHelp')}
            </Link>
          </div>
        </div>
      )}
    </div>
  );
};
