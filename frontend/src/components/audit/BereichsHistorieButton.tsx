/**
 * BereichsHistorieButton — einheitliche Aenderungshistorie direkt im jeweiligen
 * Arbeitsbereich (Zeiterfassung, Antraege, Kolonnen, Branche, Einstellungen ...).
 * Nutzt GET /api/v1/audit/bereich/{bereich}; Admins sehen den gesamten Mandanten,
 * Mitarbeiter ausschliesslich ihre eigenen ausgeloesten Aenderungen.
 */
import React, { useCallback, useState } from 'react';
import { ChevronDown, ChevronUp, History, RefreshCw } from 'lucide-react';
import { Button, Card, CardContent, ErrorBanner, Spinner } from '../common';
import { useAuth } from '../../hooks';
import { getBereichsHistorie, getErrorMessage } from '../../services';
import type { AuditBereich, BereichsHistorie } from '../../types';
import { AuditTimelineList } from './AuditTimelineList';

export interface BereichsHistorieButtonProps {
  bereich: AuditBereich;
  label?: string;
}

export const BereichsHistorieButton: React.FC<BereichsHistorieButtonProps> = ({
  bereich,
  label = 'Änderungshistorie',
}) => {
  const { isAdmin } = useAuth();
  const [offen, setOffen] = useState(false);
  const [daten, setDaten] = useState<BereichsHistorie | null>(null);
  const [laedt, setLaedt] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);

  const laden = useCallback(async () => {
    setLaedt(true);
    setFehler(null);
    try {
      setDaten(await getBereichsHistorie(bereich, 30));
    } catch (err) {
      setFehler(getErrorMessage(err));
    } finally {
      setLaedt(false);
    }
  }, [bereich]);

  const umschalten = () => {
    const naechst = !offen;
    setOffen(naechst);
    if (naechst && !daten && !laedt) {
      void laden();
    }
  };

  return (
    <div className="min-w-0 max-w-full space-y-3">
      <div className="flex min-w-0 flex-wrap items-center gap-2">
        <Button
          variant="secondary"
          size="sm"
          onClick={umschalten}
          aria-expanded={offen}
          className="max-w-full whitespace-normal text-start"
        >
          <History className="me-1.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span className="min-w-0 break-words">{label}</span>
          {offen ? (
            <ChevronUp className="ms-1.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          ) : (
            <ChevronDown className="ms-1.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          )}
        </Button>
      </div>

      {offen && (
        <Card variant="bordered" className="min-w-0 max-w-full overflow-hidden bg-surface-sunken/70">
          <CardContent className="min-w-0 space-y-3 pt-4">
            <div className="flex min-w-0 flex-wrap items-center justify-between gap-2">
              <div className="min-w-0">
                <h2 className="break-words text-sm font-semibold text-ink">
                  {daten?.titel ?? label} — Änderungsverlauf
                </h2>
                <p className="break-words text-xs text-ink-muted">
                  {daten?.nur_eigene
                    ? 'Zeigt ausschließlich Ihre eigenen protokollierten Änderungen in diesem Bereich.'
                    : 'Revisionssicheres Audit-Protokoll (Alt → Neu, Bearbeiter und Zeitstempel).'}
                </p>
              </div>
              <Button variant="ghost" size="sm" onClick={() => void laden()} disabled={laedt} className="shrink-0">
                <RefreshCw className="me-1 h-3.5 w-3.5" aria-hidden="true" />
                Aktualisieren
              </Button>
            </div>

            <ErrorBanner message={fehler} />

            {laedt && !daten ? (
              <Spinner size="sm" />
            ) : daten && daten.gesamt === 0 ? (
              <p className="rounded border border-ink-border bg-surface p-3 text-xs text-ink-muted">
                In diesem Bereich sind noch keine Änderungen protokolliert.
              </p>
            ) : daten ? (
              <AuditTimelineList items={daten.items} showObjectLink={isAdmin} />
            ) : null}
          </CardContent>
        </Card>
      )}
    </div>
  );
};
