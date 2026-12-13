/**
 * IntegritaetsKarte — GoBD-Integritaetsprüfung der Audit-Hash-Chain.
 * Zeigt Kennzahlen, den Prüfzeitpunkt und bei Manipulation die erste
 * ungültige Sequenz. Der Button startet die serverseitige Prüfung.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { AlertOctagon, CheckCircle2, RefreshCw, ShieldCheck } from 'lucide-react';
import { Button, Card, CardContent, CardHeader, CardTitle, ErrorBanner, Spinner } from '../common';
import { formatDateTime } from '../../utils';
import { getAuditHealth, getErrorMessage, runManualCheck, verifyIntegrity } from '../../services';
import toast from 'react-hot-toast';
import type { AuditHealth, IntegrityReport } from '../../types';

export const IntegritaetsKarte: React.FC = () => {
  const [health, setHealth] = useState<AuditHealth | null>(null);
  const [report, setReport] = useState<IntegrityReport | null>(null);
  const [fehler, setFehler] = useState<string | null>(null);
  const [laedt, setLaedt] = useState(true);
  const [prueft, setPrueft] = useState(false);

  const laden = useCallback(async () => {
    setLaedt(true);
    setFehler(null);
    try {
      setHealth(await getAuditHealth());
    } catch (error) {
      setFehler(getErrorMessage(error));
      setHealth(null);
    } finally {
      setLaedt(false);
    }
  }, []);

  useEffect(() => {
    laden();
  }, [laden]);

  const pruefen = async () => {
    setPrueft(true);
    setFehler(null);
    try {
      const ergebnis = await verifyIntegrity();
      setReport(ergebnis);
      setHealth({
        total_entries: ergebnis.total_entries,
        valid_entries: ergebnis.valid_entries,
        invalid_entries: ergebnis.invalid_entries,
        integrity_percentage: ergebnis.integrity_percentage,
      });
      if (ergebnis.invalid_entries > 0) {
        toast.error('Manipulation erkannt — Audit-Log prüfen!');
      } else {
        toast.success('Hash-Chain unversehrt');
      }
    } catch (error) {
      setFehler(getErrorMessage(error));
    } finally {
      setPrueft(false);
    }
  };

  const manuell = async () => {
    setPrueft(true);
    try {
      const ergebnis = await runManualCheck();
      toast.success(
        typeof ergebnis.message === 'string' ? ergebnis.message : 'Prüfung ausgeführt'
      );
      await laden();
    } catch (error) {
      toast.error(getErrorMessage(error));
    } finally {
      setPrueft(false);
    }
  };

  const unversehrt = health !== null && health.invalid_entries === 0;

  return (
    <Card variant="elevated">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle>
            <span className="inline-flex items-center gap-2">
              <ShieldCheck className="h-5 w-5 text-primary-600" aria-hidden />
              Integrität der Audit-Hash-Chain
            </span>
          </CardTitle>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="ghost" onClick={manuell} isLoading={prueft}>
              Prüfung protokollieren
            </Button>
            <Button size="sm" onClick={pruefen} isLoading={prueft}>
              <RefreshCw className="mr-1 h-4 w-4" aria-hidden />
              Integrität prüfen
            </Button>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <ErrorBanner message={fehler} className="mb-3" />
        {laedt && !health ? (
          <Spinner size="md" />
        ) : health ? (
          <div className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-4">
              <div className="rounded-lg border border-ink-border bg-surface-sunken p-3">
                <p className="text-xs font-medium uppercase tracking-wide text-ink-muted">Einträge</p>
                <p className="text-2xl font-semibold tabular-nums text-ink">
                  {health.total_entries}
                </p>
              </div>
              <div className="rounded-lg border border-green-200 bg-green-50 p-3">
                <p className="text-xs font-medium uppercase tracking-wide text-green-800">Gültig</p>
                <p className="text-2xl font-semibold tabular-nums text-green-900">
                  {health.valid_entries}
                </p>
              </div>
              <div
                className={
                  health.invalid_entries > 0
                    ? 'rounded-lg border border-red-300 bg-red-50 p-3'
                    : 'rounded-lg border border-ink-border bg-surface-sunken p-3'
                }
              >
                <p className="text-xs font-medium uppercase tracking-wide text-ink-muted">
                  Ungültig
                </p>
                <p className="text-2xl font-semibold tabular-nums text-ink">
                  {health.invalid_entries}
                </p>
              </div>
              <div className="rounded-lg border border-ink-border bg-surface-sunken p-3">
                <p className="text-xs font-medium uppercase tracking-wide text-ink-muted">
                  Integrität
                </p>
                <p className="text-2xl font-semibold tabular-nums text-ink">
                  {health.integrity_percentage.toFixed(1).replace('.', ',')} %
                </p>
              </div>
            </div>

            <p
              className={
                unversehrt
                  ? 'flex items-center gap-1.5 text-sm font-medium text-green-800'
                  : 'flex items-center gap-1.5 text-sm font-medium text-red-800'
              }
              role="status"
            >
              {unversehrt ? (
                <CheckCircle2 className="h-4 w-4" aria-hidden />
              ) : (
                <AlertOctagon className="h-4 w-4" aria-hidden />
              )}
              {unversehrt
                ? 'Alle Einträge sind hash-verkettet und unverändert.'
                : `Manipulation erkannt: ${health.invalid_entries} Eintrag/Einträge ungültig.`}
            </p>

            {report && (
              <div className="rounded-lg border border-ink-border bg-surface p-3 text-sm">
                <p className="text-ink">
                  Prüfung vom {formatDateTime(report.check_timestamp)} ·{' '}
                  {report.valid_entries} von {report.total_entries} Einträgen gültig
                  {report.first_tampered_entry && (
                    <>
                      {' '}
                      · erster ungültiger Eintrag:{' '}
                      <span className="font-mono text-xs">{report.first_tampered_entry}</span>
                    </>
                  )}
                </p>
                {report.entries.filter((e) => !e.is_valid).length > 0 && (
                  <ul className="mt-2 max-h-48 space-y-1 overflow-y-auto text-xs text-red-800">
                    {report.entries
                      .filter((e) => !e.is_valid)
                      .slice(0, 50)
                      .map((eintrag) => (
                        <li key={eintrag.entry_id}>
                          Sequenz {eintrag.sequence_number}: {eintrag.error_message ?? 'ungültig'}
                        </li>
                      ))}
                  </ul>
                )}
              </div>
            )}
          </div>
        ) : (
          <p className="text-sm text-ink-muted">Keine Integritätsdaten verfügbar.</p>
        )}
      </CardContent>
    </Card>
  );
};
