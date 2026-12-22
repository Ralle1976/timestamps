/**
 * Prüf-Kontext einer Antragsentscheidung (Resturlaub, Beschäftigungsstatus/Austritt,
 * Team-Kollisionen) als Karte im Prüf-Panel.
 * Die Karte ist ein einziger Rahmen mit Haarlinien: die Schichtkante trägt den Status,
 * innen liegen keine weiteren Kästen.
 */

import React from 'react';
import { AlertTriangle, CheckCircle2 } from 'lucide-react';
import { InlineAlert, Spinner } from '../common';
import { formatDate } from '../../utils';
import type { AntragPruefKontext, AntragResponse } from '../../types';
import { ANTRAG_TYP_LABELS, formatAntragTage, formatDezimalzahl } from './antragLabels';
import { hatKritischeWarnung, statusAnzeige } from './antragPruefKontext';

// Datumsbereich im Fließtext der Backend-Warnungen; die erfassende Gruppe trennt
// beim split() die Treffer von dem Text dazwischen.
const DATUMSBEREICH = /(\d{2}\.\d{2}\.\d{4} – \d{2}\.\d{2}\.\d{4})/;

interface AntragWarnhinweiseProps {
  warnungen: string[];
}

// Marker unter dem Icon, der Satz beginnt in Spalte mit der Überschrift: der
// Punkt macht vier Sätze in der schmalen Dialog-Spalte zählbar. balance statt
// pretty: Chrome beendet sonst zweizeilige Sätze auf einem Einzelwort.
const WARNUNGSZEILE =
  'relative pl-[22px] [text-wrap:balance] before:absolute before:left-[5px] before:top-[0.55em] before:h-1 before:w-1 before:rounded-full before:bg-current';

/** Warnsätze des Prüf-Kontexts; Datumsbereiche reißen nicht am Gedankenstrich. */
export const AntragWarnhinweise: React.FC<AntragWarnhinweiseProps> = ({ warnungen }) => (
  <ul className="mt-2 space-y-1.5">
    {warnungen.map((w) => (
      <li key={w} className={WARNUNGSZEILE}>
        {w.split(DATUMSBEREICH).map((teil, i) =>
          i % 2 === 1 ? (
            <span key={i} className="whitespace-nowrap">
              {teil}
            </span>
          ) : (
            teil
          ),
        )}
      </li>
    ))}
  </ul>
);

interface AntragPruefKontextCardProps {
  kontext: AntragPruefKontext | null;
  selectedRequest: AntragResponse;
  statusInfo: ReturnType<typeof statusAnzeige>;
  loadingKontext: boolean;
  kontextError: string | null;
}

export const AntragPruefKontextCard: React.FC<AntragPruefKontextCardProps> = ({
  kontext,
  selectedRequest,
  statusInfo,
  loadingKontext,
  kontextError,
}) => {
  const hasCriticalWarning = hatKritischeWarnung(kontext);
  const statusBadgeClass =
    statusInfo.tone === 'danger'
      ? 'border-danger-600/40 bg-danger-50 text-danger-600'
      : statusInfo.tone === 'warning'
        ? 'border-warning-600/40 bg-warning-50 text-warning-600'
        : 'border-success-600/30 bg-success-50 text-success-600';
  const StatusIcon = statusInfo.tone === 'success' ? CheckCircle2 : AlertTriangle;

  return (
    <div
      data-testid="approval-context-card"
      className={
        hasCriticalWarning
          ? 'zr-schichtkante-blockiert rounded-lg border border-danger-600/40 bg-surface-canvas p-3.5 text-sm'
          : 'zr-schichtkante-ruht rounded-lg border border-ink-border bg-surface-canvas p-3.5 text-sm'
      }
    >
      <div className="space-y-1">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1.5">
          <p className="font-semibold text-ink">
            {kontext?.mitarbeiter_name ?? selectedRequest.mitarbeiter_name ?? 'Mitarbeiter'}
          </p>
          <span
            data-testid="approval-employee-status-badge"
            className={`inline-flex items-center gap-1 rounded border px-2.5 py-1 text-xs font-semibold ${statusBadgeClass}`}
          >
            <StatusIcon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>{statusInfo.label}</span>
          </span>
        </div>

        <p data-testid="approval-zeitraum" className="text-xs tabular-nums text-ink-muted">
          {ANTRAG_TYP_LABELS[selectedRequest.typ] ?? selectedRequest.typ} ·{' '}
          <span className="whitespace-nowrap">
            {formatDate(selectedRequest.von_datum)} – {formatDate(selectedRequest.bis_datum)}
          </span>
        </p>

        {kontext && (
          <p
            data-testid="approval-umfang"
            className="flex flex-wrap items-baseline gap-x-1.5 text-ink"
          >
            <span className="font-semibold tabular-nums">
              {formatDezimalzahl(kontext.beantragte_arbeitstage)}
            </span>
            <span className="text-xs text-ink-muted">Tage</span>
            <span aria-hidden="true">·</span>
            <span className="font-semibold tabular-nums">
              {formatDezimalzahl(kontext.geschaetzte_stunden)}
            </span>
            <span className="text-xs text-ink-muted">Std.</span>
          </p>
        )}
      </div>

      {selectedRequest.grund && (
        <p className="mt-2 text-xs text-ink">
          <span className="font-medium text-ink-muted">Grund:</span> {selectedRequest.grund}
        </p>
      )}

      {loadingKontext ? (
        <div className="mt-3 flex items-center gap-2 border-t border-ink-border pt-3 text-xs text-ink-muted">
          <Spinner size="sm" />
          <span>Lade Resturlaub, Beschäftigungsstatus und Team-Kollisionen…</span>
        </div>
      ) : kontextError ? (
        <InlineAlert variant="warning" className="mt-3">
          Prüf-Kontext konnte nicht vollständig geladen werden: {kontextError}
        </InlineAlert>
      ) : (
        kontext && (
          <>
            <div className="mt-3 grid grid-cols-1 gap-y-3 border-t border-ink-border pt-3 text-xs sm:grid-cols-2 sm:gap-y-0">
              <div data-testid="approval-resturlaub-box" className="sm:pr-4">
                <p className="font-semibold text-ink">Urlaubskonto ({kontext.jahr})</p>
                {kontext.urlaubskonto_vorhanden ? (
                  <div className="mt-1 space-y-0.5 tabular-nums text-ink-muted">
                    <p>
                      Resturlaub aktuell:{' '}
                      <strong className="text-ink">
                        {formatAntragTage(kontext.resturlaub_tage)}
                      </strong>{' '}
                      (Anspruch {formatAntragTage(kontext.jahresanspruch_tage)} · verbraucht{' '}
                      {formatAntragTage(kontext.verbraucht_tage)})
                    </p>
                    {selectedRequest.typ === 'urlaub' &&
                      kontext.resturlaub_nach_genehmigung != null && (
                        <p>
                          Nach Genehmigung:{' '}
                          <strong
                            className={
                              kontext.resturlaub_ueberschritten ? 'text-danger-600' : 'text-ink'
                            }
                          >
                            {formatAntragTage(kontext.resturlaub_nach_genehmigung)}
                          </strong>
                        </p>
                      )}
                  </div>
                ) : (
                  <p className="mt-1 text-ink-muted">
                    Kein Urlaubskonto für {kontext.jahr} hinterlegt.
                  </p>
                )}
              </div>

              <div
                data-testid="approval-kollisionen-box"
                className="border-t border-ink-border pt-3 sm:border-l sm:border-t-0 sm:pl-4 sm:pt-0"
              >
                <p className="font-semibold text-ink">
                  Team-Kollisionen ({kontext.kollisionen.length})
                </p>
                {kontext.kollisionen.length === 0 ? (
                  <p className="mt-1 flex items-center gap-1 text-success-600">
                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    <span>Keine Kollisionen in der Kolonne</span>
                  </p>
                ) : (
                  <ul className="mt-1 space-y-1 text-ink-muted">
                    {kontext.kollisionen.map((k) => (
                      <li
                        key={`${k.user_id}-${k.von_datum}`}
                        className="flex flex-wrap items-center gap-1.5 tabular-nums"
                      >
                        <span className="font-medium text-ink">{k.name}</span>
                        {k.ist_vertreter && (
                          <span className="rounded border border-danger-600/40 bg-danger-50 px-1.5 py-0.5 text-[11px] font-semibold text-danger-600">
                            Vertreter
                          </span>
                        )}
                        <span className="whitespace-nowrap">
                          ({formatDate(k.von_datum)} – {formatDate(k.bis_datum)})
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>

            {kontext.warnungen.length > 0 && (
              <div
                role={hasCriticalWarning ? 'alert' : 'status'}
                data-testid="approval-context-warnings"
                className={`mt-3 border-t border-ink-border pt-3 ${
                  hasCriticalWarning ? 'text-danger-600' : 'text-ink'
                }`}
              >
                <p
                  className={`flex items-center gap-1.5 text-xs font-semibold ${
                    hasCriticalWarning ? 'text-danger-600' : 'text-warning-600'
                  }`}
                >
                  <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  <span>Warnhinweise ({kontext.warnungen.length})</span>
                </p>
                <AntragWarnhinweise warnungen={kontext.warnungen} />
              </div>
            )}
          </>
        )
      )}
    </div>
  );
};

