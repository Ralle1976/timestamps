/**
 * AuditKette — die Hash-Chain als Tabelle (neueste zuerst) mit
 * Sequenz, Aktion, Objekt, Bearbeiter, Zeitpunkt und Hash-Kurzform.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { ChevronDown, Link2, RefreshCw } from 'lucide-react';
import { Button, Card, CardContent, CardHeader, CardTitle, ErrorBanner, Spinner } from '../common';
import { formatDateTime } from '../../utils';
import { getAuditChain, getErrorMessage } from '../../services';
import type { AuditChainEintrag } from '../../types';

const SEITENGROESSE = 100;

export const AuditKette: React.FC = () => {
  const [eintraege, setEintraege] = useState<AuditChainEintrag[]>([]);
  const [laedt, setLaedt] = useState(true);
  const [fehler, setFehler] = useState<string | null>(null);
  const [offset, setOffset] = useState(0);

  const laden = useCallback(
    async (neuerOffset: number) => {
      setLaedt(true);
      setFehler(null);
      try {
        const seite = await getAuditChain(SEITENGROESSE, neuerOffset);
        setEintraege((bisher) => (neuerOffset === 0 ? seite : [...bisher, ...seite]));
        setOffset(neuerOffset + seite.length);
      } catch (error) {
        setFehler(getErrorMessage(error));
      } finally {
        setLaedt(false);
      }
    },
    []
  );

  useEffect(() => {
    laden(0);
  }, [laden]);

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle>
            <span className="inline-flex items-center gap-2">
              <Link2 className="h-5 w-5 text-primary-ink" aria-hidden />
              Audit-Kette
            </span>
          </CardTitle>
          <Button size="sm" variant="ghost" onClick={() => laden(0)} isLoading={laedt}>
            <RefreshCw className="me-1 h-4 w-4" aria-hidden />
            Neu laden
          </Button>
        </div>
      </CardHeader>
      <CardContent>
        <ErrorBanner message={fehler} className="mb-3" />
        {laedt && eintraege.length === 0 ? (
          <Spinner size="md" />
        ) : eintraege.length === 0 ? (
          <p className="py-6 text-center text-sm text-ink-muted">Noch keine Audit-Einträge.</p>
        ) : (
          <div
            tabIndex={0}
            role="region"
            aria-label="Audit-Kette"
            className="overflow-x-auto"
          >
            <table className="min-w-full text-sm">
              <caption className="sr-only">Audit-Kette, neueste Einträge zuerst</caption>
              <thead className="bg-surface-sunken text-xs uppercase tracking-wide text-ink-muted">
                <tr>
                  <th scope="col" className="px-2 py-2 text-right">Seq.</th>
                  <th scope="col" className="px-2 py-2 text-left">Zeitpunkt</th>
                  <th scope="col" className="px-2 py-2 text-left">Aktion</th>
                  <th scope="col" className="px-2 py-2 text-left">Objekt</th>
                  <th scope="col" className="px-2 py-2 text-left">Bearbeiter</th>
                  <th scope="col" className="px-2 py-2 text-left">Hash (Anfang)</th>
                </tr>
              </thead>
              <tbody>
                {eintraege.map((eintrag) => (
                  <tr key={eintrag.id} className="border-t border-ink-border/70 odd:bg-surface even:bg-surface-sunken/60">
                    <td className="px-2 py-1.5 text-right tabular-nums text-ink-muted">
                      {eintrag.sequence_number}
                    </td>
                    <td className="whitespace-nowrap px-2 py-1.5 text-ink">
                      {formatDateTime(eintrag.timestamp)}
                    </td>
                    <td className="px-2 py-1.5">
                      <span className="rounded bg-primary-50 px-1.5 py-0.5 text-xs font-medium text-primary-ink">
                        {eintrag.aktion}
                      </span>
                    </td>
                    <td className="px-2 py-1.5 text-ink">
                      {eintrag.entitaet_typ}
                      <span className="ms-1 font-mono text-[10px] text-ink-muted">
                        {eintrag.entitaet_id.slice(0, 8)}…
                      </span>
                    </td>
                    <td className="px-2 py-1.5 text-ink">
                      {eintrag.user_name ?? (eintrag.user_id ? 'Unbekannt' : 'System')}
                    </td>
                    <td className="px-2 py-1.5 font-mono text-[10px] text-ink-muted">
                      {eintrag.current_hash?.slice(0, 12) ?? '—'}…
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {eintraege.length > 0 && eintraege.length % SEITENGROESSE === 0 && (
          <div className="mt-3 flex justify-center">
            <Button variant="ghost" size="sm" onClick={() => laden(offset)} isLoading={laedt}>
              <ChevronDown className="me-1 h-4 w-4" aria-hidden />
              Weitere Einträge
            </Button>
          </div>
        )}
      </CardContent>
    </Card>
  );
};
