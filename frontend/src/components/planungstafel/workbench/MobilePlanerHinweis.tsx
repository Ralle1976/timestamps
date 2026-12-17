/**
 * MobilePlanerHinweis (Issue #19 — Smartphone-Kombi)
 * Einblendbarer Hinweis auf Smartphones (< 768 px): empfiehlt Tablet oder
 * Desktop, erlaubt "Trotzdem öffnen" sowie "Zukünftig nicht mehr anzeigen".
 */
import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, MonitorSmartphone } from 'lucide-react';

export interface MobilePlanerHinweisProps {
  offen: boolean;
  onBestaetigen: (zukuenftigAusblenden: boolean) => void;
  zurueckZiel?: string;
}

export const MobilePlanerHinweis: React.FC<MobilePlanerHinweisProps> = ({
  offen,
  onBestaetigen,
  zurueckZiel = '/cockpit',
}) => {
  const [nichtMehrZeigen, setNichtMehrZeigen] = useState(false);

  if (!offen) return null;

  return (
    <section
      aria-label="Smartphone-Hinweis für den Planer"
      data-testid="planer-mobile-hinweis"
      className="md:hidden rounded-xl border border-amber-300 bg-surface p-4 shadow-sm dark:border-amber-700/70"
    >
      <div className="flex items-start gap-3">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-200">
          <MonitorSmartphone className="h-5 w-5" aria-hidden="true" />
        </div>
        <div className="min-w-0 flex-1 space-y-2">
          <h2 className="text-base font-semibold text-ink">
            Tablet oder Desktop für den Planer empfohlen
          </h2>
          <p className="text-sm leading-relaxed text-ink-muted">
            Die Mehrfachwochen-Plantafel ist auf größeren Bildschirmen am übersichtlichsten.
            Auf dem Smartphone steht eine kompakte Tageskarten-Ansicht bereit — oder Sie wechseln
            jederzeit zur vollen Tafel.
          </p>

          <label className="flex min-h-[44px] cursor-pointer items-center gap-2.5 rounded-lg px-1 py-1 text-sm text-ink select-none">
            <input
              type="checkbox"
              checked={nichtMehrZeigen}
              onChange={(e) => setNichtMehrZeigen(e.target.checked)}
              data-testid="planer-mobile-hinweis-checkbox"
              className="h-5 w-5 rounded border-ink-border text-primary-600 focus:ring-primary-500"
            />
            <span>Zukünftig nicht mehr anzeigen</span>
          </label>

          <div className="flex flex-wrap items-center gap-2 pt-1">
            <button
              type="button"
              data-testid="planer-mobile-hinweis-oeffnen"
              onClick={() => onBestaetigen(nichtMehrZeigen)}
              className="inline-flex min-h-[44px] flex-1 items-center justify-center rounded-lg bg-primary-600 px-4 py-2 text-sm font-semibold text-primary-contrast transition hover:bg-primary-700"
            >
              Trotzdem mobil öffnen
            </button>
            <Link
              to={zurueckZiel}
              data-testid="planer-mobile-hinweis-zurueck"
              className="inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-lg border border-ink-border bg-canvas px-3 py-2 text-sm font-medium text-ink transition hover:bg-surface-sunken"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              <span>Zur Leitstelle</span>
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
};
