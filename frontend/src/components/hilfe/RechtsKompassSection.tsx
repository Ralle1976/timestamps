/**
 * RechtsKompassSection (Wave 8A)
 * Zeigt transparent und ohne schoenfaerbende Versprechen, welche EU-/DACH-Vorgaben
 * im Code belegbar validiert sind, welche Regeln im Ausbau stecken und wo
 * rechtlicher/betrieblicher Klaerungsbedarf besteht (inkl. BAG 5 AZR 51/24).
 */
import React, { useMemo, useState } from 'react';
import {
  AlertTriangle,
  ExternalLink,
  GitPullRequest,
  Info,
  Scale,
  ShieldCheck,
} from 'lucide-react';
import {
  LEGAL_COMPASS_ENTRIES,
  LEGAL_STATUS_META,
  OFFICIAL_PRIMARY_SOURCES,
  OPEN_SOURCE_CONTRIBUTION_URL,
  type LegalStatus,
} from '../../data/legalCompassContent';
import { useI18n } from '../../i18n';
import { cn } from '../../utils';

export interface RechtsKompassSectionProps {
  searchQuery?: string;
}

type StatusFilter = 'alle' | LegalStatus;

const FILTER_OPTIONS: { id: StatusFilter; label: string }[] = [
  { id: 'alle', label: 'Alle Punkte' },
  { id: 'validiert', label: 'Belegbar & validiert' },
  { id: 'im_ausbau', label: 'Im Ausbau' },
  { id: 'offen', label: 'Rechtlich offen' },
];

export const RechtsKompassSection: React.FC<RechtsKompassSectionProps> = ({
  searchQuery = '',
}) => {
  const { t } = useI18n();
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('alle');
  const q = searchQuery.trim().toLowerCase();

  const entries = useMemo(() => {
    return LEGAL_COMPASS_ENTRIES.filter((item) => {
      if (statusFilter !== 'alle' && item.status !== statusFilter) {
        return false;
      }
      if (!q) return true;
      return (
        item.titel.toLowerCase().includes(q) ||
        item.norm.toLowerCase().includes(q) ||
        item.zusammenfassung.toLowerCase().includes(q) ||
        item.systemBeleg.toLowerCase().includes(q) ||
        item.offeneGrenze.toLowerCase().includes(q)
      );
    });
  }, [statusFilter, q]);

  return (
    <section
      id="rechtskompass"
      aria-labelledby="rechtskompass-heading"
      data-testid="rechtskompass-section"
      className="space-y-4 rounded-xl border border-ink-border bg-surface p-5 shadow-sm sm:p-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-ink-border pb-4">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-primary-ink">
            <Scale className="h-4 w-4" aria-hidden="true" />
            <span>EU-/DACH-Rechtskompass &amp; Validierbarkeit</span>
          </div>
          <h2 id="rechtskompass-heading" className="text-lg font-bold text-ink sm:text-xl">
            Was im System belegbar geprüft wird — und wo offener Klärungsbedarf bleibt
          </h2>
          <p className="max-w-3xl text-xs leading-relaxed text-ink-muted sm:text-sm">
            Keine Rechtsberatung und keine pauschalen „100%-Konformitäts“-Versprechen: Jede
            Aussage trennt klar zwischen nachweisbar im Code getesteten Regeln, laufenden
            Schnittstellen-Ausbauten und rechtlich/betrieblich offenen Fragen.
          </p>
        </div>

        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Statusfilter Rechtskompass">
          {FILTER_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => setStatusFilter(opt.id)}
              aria-pressed={statusFilter === opt.id}
              className={cn(
                'min-h-[40px] rounded-md border px-2.5 py-1 text-xs font-semibold transition-colors',
                statusFilter === opt.id
                  ? 'border-primary-600 bg-primary-600 text-primary-contrast'
                  : 'border-ink-border bg-surface-canvas text-ink hover:bg-surface-sunken'
              )}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {/* Hervorgehobener Hinweis: Automatischer Pausenabzug nach BAG 5 AZR 51/24 */}
      <div
        data-testid="bag-pause-notice"
        className="flex items-start gap-3 rounded-lg border border-warning-600/30 bg-warning-50/70 p-4 text-xs leading-relaxed text-ink"
      >
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-warning-600" aria-hidden="true" />
        <div className="space-y-1">
          <p className="font-bold text-ink">
            Praxis-Hinweis Automatischer Pausenabzug (§ 4 ArbZG · BAG 5 AZR 51/24 vom 12.02.2025)
          </p>
          <p className="text-ink-muted">
            Ein automatischer Pausenabzug ist nicht pauschal verboten, liefert im Streitfall aber{' '}
            <strong className="text-ink">keinen Beweis</strong>, dass die Pause tatsächlich gewährt
            wurde. Deshalb ist die Pausenautomatik hier standardmäßig aus (Opt-in), verlangt
            Blöcke ≥ 15 Min. und legt jeden automatischen Abzug zur Prüfung bzw. Korrektur in die{' '}
            <strong className="text-ink">Konflikt-Inbox (/inbox)</strong>.
          </p>
        </div>
      </div>

      {entries.length === 0 ? (
        <div className="rounded-lg border border-ink-border bg-surface-canvas p-6 text-center text-sm text-ink-muted">
          Keine Einträge im Rechtskompass für „{searchQuery}“ gefunden.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {entries.map((entry) => {
            const meta = LEGAL_STATUS_META[entry.status];
            return (
              <article
                key={entry.id}
                className="flex flex-col justify-between gap-3 rounded-lg border border-ink-border bg-surface-canvas p-4"
              >
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-ink-muted">
                      {entry.norm}
                    </span>
                    <span
                      className={cn(
                        'inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-bold',
                        meta.badgeClass
                      )}
                    >
                      <span aria-hidden="true">{meta.symbol}</span>
                      <span>{entry.statusLabel}</span>
                    </span>
                  </div>
                  <h3 className="text-sm font-bold text-ink">{entry.titel}</h3>
                  <p className="text-xs leading-relaxed text-ink-muted">{entry.zusammenfassung}</p>
                  <div className="rounded border border-ink-border bg-surface p-2.5 text-xs">
                    <div className="flex items-center gap-1 font-semibold text-ink">
                      <ShieldCheck
                        className="h-3.5 w-3.5 shrink-0 text-success-600"
                        aria-hidden="true"
                      />
                      <span>{t('hilfe.legalCompass.systemEvidence')}</span>
                    </div>
                    <p className="mt-0.5 text-ink-muted">{entry.systemBeleg}</p>
                  </div>
                  <div className="rounded border border-ink-border bg-surface p-2.5 text-xs">
                    <div className="flex items-center gap-1 font-semibold text-ink">
                      <Info className="h-3.5 w-3.5 shrink-0 text-warning-600" aria-hidden="true" />
                      <span>{t('hilfe.legalCompass.openBoundary')}</span>
                    </div>
                    <p className="mt-0.5 text-ink-muted">{entry.offeneGrenze}</p>
                  </div>
                </div>
                <div className="flex items-center justify-between border-t border-ink-border pt-2 text-xs">
                  <a
                    href={entry.quelleUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 font-semibold text-primary-ink hover:underline"
                  >
                    <span>{entry.quelleLabel}</span>
                    <ExternalLink className="h-3 w-3" aria-hidden="true" />
                  </a>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {/* Öffentliche Primärquellen & Open-Source-Einladung */}
      <div className="grid grid-cols-1 gap-4 pt-2 lg:grid-cols-12">
        <div className="rounded-lg border border-ink-border bg-surface-canvas p-4 lg:col-span-7">
          <h3 className="text-sm font-bold text-ink">
            Öffentliche Primärquellen zum Nachlesen (EU / DE)
          </h3>
          <ul className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2">
            {OFFICIAL_PRIMARY_SOURCES.map((src) => (
              <li key={src.url} className="rounded border border-ink-border bg-surface p-2.5 text-xs">
                <a
                  href={src.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 font-semibold text-primary-ink hover:underline"
                >
                  <span>{src.label}</span>
                  <ExternalLink className="h-3 w-3 shrink-0" aria-hidden="true" />
                </a>
                <p className="mt-0.5 text-[11px] text-ink-muted">{src.hinweis}</p>
              </li>
            ))}
          </ul>
        </div>

        <div
          data-testid="open-source-legal-contribute"
          className="flex flex-col justify-between gap-3 rounded-lg border border-primary-600/30 bg-primary-50/50 p-4 lg:col-span-5"
        >
          <div className="space-y-1.5">
            <div className="inline-flex items-center gap-1.5 text-xs font-bold text-primary-ink">
              <GitPullRequest className="h-4 w-4" aria-hidden="true" />
              <span>Open Source: Rechtliches &amp; fachliches Wissen beitragen</span>
            </div>
            <p className="text-xs leading-relaxed text-ink-muted">
              TimeStamps ist ein offenes Open-Source-Projekt. Wenn Sie neue Urteile, Fehler in einer
              Auslegung, Tarif-Sonderregeln oder Verbesserungen für Lohn-/Schnittstellen kennen,
              teilen Sie diese bitte belegbar mit Quellenangabe — so bleibt das Projekt für alle
              Betriebe transparent und aktuell.
            </p>
          </div>
          <a
            href={OPEN_SOURCE_CONTRIBUTION_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex min-h-[40px] items-center justify-center gap-1.5 rounded-md bg-primary-600 px-3 py-2 text-xs font-semibold text-primary-contrast hover:bg-primary-700"
          >
            <span>Issue / Beitrag auf GitHub einreichen</span>
            <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
          </a>
        </div>
      </div>
    </section>
  );
};
