/**
 * RechtskompassPage (Wave 8A)
 * Oeffentlich zugaengliche Uebersicht ueber validierte EU-/DACH-Rechtsregeln,
 * automatischen Pausenabzug (BAG 5 AZR 51/24), offene Grenzen & Open-Source-Mitarbeit.
 */
import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, Search, Terminal, ExternalLink } from 'lucide-react';
import { RechtsKompassSection } from '../components/hilfe/RechtsKompassSection';
import { PublicHeader } from '../components/layout/PublicHeader';

export const RechtskompassPage: React.FC = () => {
  const [query, setQuery] = useState('');

  return (
    <div className="flex min-h-screen flex-col bg-surface-canvas text-ink">
      <PublicHeader />
      <main className="flex-1 px-4 py-8">
        <div className="mx-auto max-w-6xl space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-ink-border pb-4">
            <div className="flex flex-wrap items-center gap-3">
              <Link
                to="/"
                className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-strong bg-surface px-3.5 py-2 text-sm font-semibold text-ink hover:bg-surface-sunken"
              >
                <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                <span>Zur Startseite</span>
              </Link>
              <div>
                <h1 className="text-xl font-bold text-ink">
                  TimeStamps — EU-/DACH-Rechtskompass &amp; Open-Source-Transparenz
                </h1>
                <p className="text-xs text-ink-muted">
                  Vor und nach dem Login frei abrufbar · Keine Rechtsberatung · Mitmachen willkommen
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <div className="relative w-full sm:w-64">
                <Search
                  className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
                <input
                  type="search"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Norm, Urteil oder Stichwort..."
                  aria-label="Rechtskompass durchsuchen"
                  className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface pl-9 pr-3 text-xs text-ink"
                />
              </div>
              <a
                href="/api-sandbox/"
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-strong bg-surface px-3 py-2 text-xs font-semibold text-ink hover:bg-surface-sunken"
              >
                <Terminal className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                <span>API-Sandbox</span>
                <ExternalLink className="h-3 w-3 text-ink-muted" aria-hidden="true" />
              </a>
              <Link
                to="/login"
                className="inline-flex min-h-[44px] items-center rounded-md bg-primary-600 px-3.5 py-2 text-xs font-semibold text-primary-contrast hover:bg-primary-700"
              >
                Zur Live-Demo &amp; Login →
              </Link>
            </div>
          </div>

          <RechtsKompassSection searchQuery={query} />
        </div>
      </main>
    </div>
  );
};
