/**
 * ArbeitsnachweisPanel — Bindet `GET /analytics/arbeitsnachweis` sichtbar ein:
 * Soll/Ist/Saldo, Pause, Urlaub/Krank, §3b-Zuschlagsstunden, ArbZG-Ampel,
 * Export (CSV/XLSX/PDF), EFZG >42d Slot und ResizableMaximizeCanvas.
 */
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Download, FileSpreadsheet, Printer } from 'lucide-react';
import toast from 'react-hot-toast';
import {
  Card,
  CardContent,
  ErrorBanner,
  ResizableMaximizeCanvas,
  Spinner,
} from '../common';
import { ComplianceBadge } from './ComplianceBadge';
import { EfzgHinweisSlot } from './EfzgHinweisSlot';
import { safeArray, safeNumber, useGuardedRequest } from './analyticsPanelGuards';
import {
  fetchArbeitsnachweis,
  getErrorMessage,
  savePortfolioExport,
  type ArbeitsnachweisResponse,
} from '../../services';
import type { ComplianceStatus } from '../../types';
import { cn } from '../../utils';
import { formatSaldo, formatStunden } from '../../utils/analytics';

interface Props {
  canExport?: boolean;
  initialUserId?: string;
  initialDaten?: ArbeitsnachweisResponse | null;
}

function localIso(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

function normalizeCompliance(status: string): ComplianceStatus {
  if (status === 'gruen' || status === 'gelb' || status === 'rot' || status === 'keine_daten') {
    return status;
  }
  return 'keine_daten';
}

export const ArbeitsnachweisPanel: React.FC<Props> = ({
  canExport = true,
  initialUserId = '',
  initialDaten,
}) => {
  const [von, setVon] = useState(() => {
    const heute = new Date();
    return localIso(new Date(heute.getFullYear(), heute.getMonth(), 1));
  });
  const [bis, setBis] = useState(() => localIso(new Date()));
  const [userId, setUserId] = useState(initialUserId);
  const [daten, setDaten] = useState<ArbeitsnachweisResponse | null>(initialDaten ?? null);
  const [loading, setLoading] = useState(initialDaten === undefined);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);
  const runGuarded = useGuardedRequest();

  const query = useMemo(
    () => ({
      von_datum: von,
      bis_datum: bis,
      ...(userId ? { user_id: userId } : {}),
    }),
    [von, bis, userId],
  );

  const laden = useCallback(
    () =>
      runGuarded((signal) => fetchArbeitsnachweis(query, { signal }), {
        onStart: () => {
          setLoading(true);
          setError(null);
        },
        onSuccess: (res) => setDaten(res && typeof res === 'object' ? res : null),
        onError: (err) => setError(getErrorMessage(err)),
        onFinally: () => setLoading(false),
      }),
    [runGuarded, query],
  );

  useEffect(() => {
    void laden();
  }, [laden]);

  const handleExport = async (fmt: 'csv' | 'xlsx' | 'pdf') => {
    setExporting(fmt);
    try {
      const dateiname = await savePortfolioExport('/analytics/arbeitsnachweis', fmt, query);
      toast.success(`Export gespeichert: ${dateiname}`);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setExporting(null);
    }
  };

  return (
    <div className="space-y-4" data-testid="arbeitsnachweis-panel">
      <Card variant="bordered">
        <CardContent className="space-y-3 py-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <label className="text-xs font-medium text-ink-muted">
              <span className="mb-1 block">Von</span>
              <input
                type="date"
                value={von}
                onChange={(e) => setVon(e.target.value)}
                className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
              />
            </label>
            <label className="text-xs font-medium text-ink-muted">
              <span className="mb-1 block">Bis</span>
              <input
                type="date"
                value={bis}
                onChange={(e) => setBis(e.target.value)}
                className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
              />
            </label>
            <label className="text-xs font-medium text-ink-muted">
              <span className="mb-1 block">Mitarbeiter</span>
              <select
                aria-label="Mitarbeiter im Arbeitsnachweis"
                value={userId}
                onChange={(e) => setUserId(e.target.value)}
                className="min-h-[44px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
              >
                <option value="">Alle Mitarbeiter</option>
                {(safeArray(daten?.auswaehlbare_mitarbeiter)).map((m) => (
                  <option key={m.user_id} value={m.user_id}>
                    {m.name}
                    {m.personalnummer ? ` (PN ${m.personalnummer})` : ''}
                  </option>
                ))}
              </select>
            </label>
            {canExport && (
              <div className="flex items-end gap-1.5">
                {(['csv', 'xlsx', 'pdf'] as const).map((fmt) => (
                  <button
                    key={fmt}
                    type="button"
                    disabled={exporting !== null}
                    onClick={() => void handleExport(fmt)}
                    className="inline-flex min-h-[44px] flex-1 items-center justify-center gap-1 rounded-md border border-ink-strong bg-surface px-2.5 text-xs font-semibold text-ink hover:bg-surface-sunken disabled:opacity-50"
                  >
                    {fmt === 'csv' && <Download className="h-3.5 w-3.5" aria-hidden="true" />}
                    {fmt === 'xlsx' && <FileSpreadsheet className="h-3.5 w-3.5" aria-hidden="true" />}
                    {fmt === 'pdf' && <Printer className="h-3.5 w-3.5" aria-hidden="true" />}
                    {fmt.toUpperCase()}
                  </button>
                ))}
              </div>
            )}
          </div>
          {daten?.rolle_hinweis && (
            <p className="text-xs text-ink-muted">{daten.rolle_hinweis}</p>
          )}
        </CardContent>
      </Card>

      <ErrorBanner message={error} onRetry={() => void laden()} retryLabel="Erneut laden" />

      {loading && !daten ? (
        <Spinner size="md" />
      ) : daten ? (
        (() => {
          const summe = daten.summe;
          const mitarbeiter = safeArray(daten.mitarbeiter);
          const efzgHinweise = safeArray(daten.efzg_hinweise);
          const zeitraumLabel = daten.zeitraum
            ? `${daten.zeitraum.von ?? '–'} bis ${daten.zeitraum.bis ?? '–'}`
            : '–';
          const saldoSumme = safeNumber(summe?.saldo_stunden);
          return (
            <>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
                <div className="rounded-lg border border-ink-border bg-surface p-3">
                  <p className="text-[11px] font-medium text-ink-muted">Mitarbeiter</p>
                  <p className="mt-1 text-lg font-semibold tabular-nums text-ink">{safeNumber(summe?.mitarbeiter)}</p>
                </div>
                <div className="rounded-lg border border-ink-border bg-surface p-3">
                  <p className="text-[11px] font-medium text-ink-muted">Soll-Stunden</p>
                  <p className="mt-1 text-lg font-semibold tabular-nums text-ink">
                    {formatStunden(safeNumber(summe?.soll_stunden))}
                  </p>
                </div>
                <div className="rounded-lg border border-ink-border bg-surface p-3">
                  <p className="text-[11px] font-medium text-ink-muted">Ist-Stunden</p>
                  <p className="mt-1 text-lg font-semibold tabular-nums text-ink">
                    {formatStunden(safeNumber(summe?.ist_stunden))}
                  </p>
                </div>
                <div className="rounded-lg border border-ink-border bg-surface p-3">
                  <p className="text-[11px] font-medium text-ink-muted">Saldo</p>
                  <p
                    className={cn(
                      'mt-1 text-lg font-semibold tabular-nums',
                      saldoSumme >= 0 ? 'text-success-600' : 'text-danger-600',
                    )}
                  >
                    {formatSaldo(saldoSumme)}
                  </p>
                </div>
                <div className="rounded-lg border border-ink-border bg-surface p-3">
                  <p className="text-[11px] font-medium text-ink-muted">Urlaub / Krank</p>
                  <p className="mt-1 text-sm font-semibold tabular-nums text-ink">
                    {formatStunden(safeNumber(summe?.urlaub_stunden))} / {formatStunden(safeNumber(summe?.krank_stunden))}
                  </p>
                </div>
                <div className="rounded-lg border border-ink-border bg-surface p-3">
                  <p className="text-[11px] font-medium text-ink-muted">ArbZG-Verstöße</p>
                  <div className="mt-1 flex items-center gap-2">
                    <span className="text-lg font-semibold tabular-nums text-ink">
                      {safeNumber(summe?.arbzg_verstoesse)}
                    </span>
                    <ComplianceBadge status={normalizeCompliance(summe?.compliance_status ?? 'keine_daten')} compact />
                  </div>
                </div>
              </div>

              <EfzgHinweisSlot
                hinweise={efzgHinweise}
                zeitraumLabel={zeitraumLabel}
              />

              <ResizableMaximizeCanvas
                storageKey="analytics-arbeitsnachweis"
                title="Arbeitsnachweis · Soll/Ist & Zuschläge"
                subtitle={`${mitarbeiter.length} Mitarbeiter · ${zeitraumLabel}`}
                isPrimary
              >
                {mitarbeiter.length === 0 ? (
                  <p className="py-6 text-center text-sm text-ink-muted">
                    Keine Arbeitsnachweis-Daten im gewählten Zeitraum.
                  </p>
                ) : (
                  <>
                    <div className="hidden overflow-x-auto md:block">
                      <table className="min-w-full divide-y divide-ink-border text-sm">
                        <thead className="bg-surface-sunken text-xs uppercase tracking-wide text-ink-muted">
                          <tr>
                            <th className="px-3 py-2 text-left">Mitarbeiter</th>
                            <th className="px-3 py-2 text-right">Tage</th>
                            <th className="px-3 py-2 text-right">Soll</th>
                            <th className="px-3 py-2 text-right">Ist</th>
                            <th className="px-3 py-2 text-right">Saldo</th>
                            <th className="px-3 py-2 text-right">Pause</th>
                            <th className="px-3 py-2 text-right">Urlaub / Krank</th>
                            <th className="px-3 py-2 text-right">Nacht / So / Ft</th>
                            <th className="px-3 py-2 text-right">§3/§4/§5</th>
                            <th className="px-3 py-2 text-left">Ampel</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-ink-border/70">
                          {mitarbeiter.map((m) => (
                            <tr key={m.user_id} className="hover:bg-surface-sunken">
                              <td className="whitespace-nowrap px-3 py-2">
                                <div className="font-medium text-ink">{m.name ?? '–'}</div>
                                <div className="text-xs text-ink-muted">
                                  {m.personalnummer ? `PN ${m.personalnummer}` : 'ohne PNr.'}
                                </div>
                              </td>
                              <td className="px-3 py-2 text-right tabular-nums">{safeNumber(m.tage)}</td>
                              <td className="px-3 py-2 text-right tabular-nums">{formatStunden(safeNumber(m.soll_stunden))}</td>
                              <td className="px-3 py-2 text-right tabular-nums">{formatStunden(safeNumber(m.ist_stunden))}</td>
                              <td
                                className={cn(
                                  'px-3 py-2 text-right font-semibold tabular-nums',
                                  safeNumber(m.saldo_stunden) >= 0 ? 'text-success-600' : 'text-danger-600',
                                )}
                              >
                                {formatSaldo(safeNumber(m.saldo_stunden))}
                              </td>
                              <td className="px-3 py-2 text-right tabular-nums text-ink-muted">
                                {safeNumber(m.pause_minuten)} min
                              </td>
                              <td className="px-3 py-2 text-right tabular-nums">
                                {formatStunden(safeNumber(m.urlaub_stunden))} / {formatStunden(safeNumber(m.krank_stunden))}
                              </td>
                              <td className="px-3 py-2 text-right tabular-nums text-xs">
                                {formatStunden(safeNumber(m.nacht_stunden))} / {formatStunden(safeNumber(m.sonntag_stunden))} /{' '}
                                {formatStunden(safeNumber(m.feiertag_stunden))}
                              </td>
                              <td className="px-3 py-2 text-right tabular-nums">
                                {safeNumber(m.tages_verstoesse)}/{safeNumber(m.pausen_verstoesse)}/{safeNumber(m.ruhezeit_verstoesse)}
                              </td>
                              <td className="px-3 py-2">
                                <ComplianceBadge status={normalizeCompliance(m.compliance_status ?? 'keine_daten')} compact />
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>

                    <ul className="space-y-2.5 md:hidden">
                      {mitarbeiter.map((m) => (
                        <li key={m.user_id} className="rounded-lg border border-ink-border p-3 text-sm">
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <p className="font-semibold text-ink">{m.name ?? '–'}</p>
                              <p className="text-xs text-ink-muted">
                                {safeNumber(m.tage)} Tage · Pause {safeNumber(m.pause_minuten)} min
                              </p>
                            </div>
                            <ComplianceBadge status={normalizeCompliance(m.compliance_status ?? 'keine_daten')} compact />
                          </div>
                          <dl className="mt-2 grid grid-cols-2 gap-1.5 text-xs">
                            <div className="flex justify-between">
                              <dt className="text-ink-muted">Soll / Ist</dt>
                              <dd className="tabular-nums">
                                {formatStunden(safeNumber(m.soll_stunden))} / {formatStunden(safeNumber(m.ist_stunden))}
                              </dd>
                            </div>
                            <div className="flex justify-between">
                              <dt className="text-ink-muted">Saldo</dt>
                              <dd className="font-semibold tabular-nums">{formatSaldo(safeNumber(m.saldo_stunden))}</dd>
                            </div>
                          </dl>
                        </li>
                      ))}
                    </ul>
                  </>
                )}
              </ResizableMaximizeCanvas>
            </>
          );
        })()
      ) : null}
    </div>
  );
};
