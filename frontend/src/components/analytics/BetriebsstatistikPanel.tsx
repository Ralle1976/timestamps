/**
 * BetriebsstatistikPanel — Unternehmens-KPIs, Produktivitaetsquote,
 * Plan-SOLL vs. Stempel-IST Abweichungen & Rueckstellungsindikatoren.
 */
import React, { useCallback, useEffect, useState } from 'react';
import { BarChart3, CalendarClock, Download, FileSpreadsheet, Printer, TrendingUp, Users } from 'lucide-react';
import toast from 'react-hot-toast';
import { Card, CardContent, CardHeader, CardTitle, EmptyState, ErrorBanner, Spinner } from '../common';
import { KpiKarte } from './KpiKarte';
import {
  formatFixedOrDash,
  safeArray,
  safeNumber,
  useGuardedRequest,
} from './analyticsPanelGuards';
import {
  fetchBetriebsstatistik,
  saveEnterpriseExport,
  type BetriebsstatistikResponse,
} from '../../services/enterpriseAnalyticsService';
import { getErrorMessage } from '../../services';
import { formatSaldo, formatStunden } from '../../utils/analytics';

interface Props {
  canExport?: boolean;
  initialDaten?: BetriebsstatistikResponse | null;
}

function localIso(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export const BetriebsstatistikPanel: React.FC<Props> = ({ canExport = true, initialDaten }) => {
  const [von, setVon] = useState(() => `${new Date().getFullYear()}-01-01`);
  const [bis, setBis] = useState(() => localIso(new Date()));
  const [daten, setDaten] = useState<BetriebsstatistikResponse | null>(initialDaten ?? null);
  const [loading, setLoading] = useState(initialDaten === undefined);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);
  const runGuarded = useGuardedRequest();

  const laden = useCallback(
    () =>
      runGuarded(
        (signal) => fetchBetriebsstatistik({ von_datum: von, bis_datum: bis }, { signal }),
        {
          onStart: () => {
            setLoading(true);
            setError(null);
          },
          onSuccess: (res) => setDaten(res && typeof res === 'object' ? res : null),
          onError: (err) => setError(getErrorMessage(err)),
          onFinally: () => setLoading(false),
        },
      ),
    [runGuarded, von, bis],
  );

  useEffect(() => {
    void laden();
  }, [laden]);

  const handleExport = async (fmt: 'csv' | 'xlsx' | 'pdf') => {
    setExporting(fmt);
    try {
      const name = await saveEnterpriseExport('/analytics/betriebsstatistik', fmt, {
        von_datum: von,
        bis_datum: bis,
      });
      toast.success(`Betriebsstatistik gespeichert: ${name}`);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setExporting(null);
    }
  };

  return (
    <div className="space-y-4" data-testid="betriebsstatistik-panel">
      <Card variant="bordered">
        <CardContent className="py-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label htmlFor="bs-von" className="mb-1 block text-xs font-medium text-ink-muted">
                Von
              </label>
              <input
                id="bs-von"
                type="date"
                value={von}
                onChange={(e) => setVon(e.target.value)}
                className="min-h-[42px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
              />
            </div>
            <div>
              <label htmlFor="bs-bis" className="mb-1 block text-xs font-medium text-ink-muted">
                Bis
              </label>
              <input
                id="bs-bis"
                type="date"
                value={bis}
                onChange={(e) => setBis(e.target.value)}
                className="min-h-[42px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
              />
            </div>
            <div className="flex flex-wrap items-end gap-1.5">
              {canExport &&
                (['csv', 'xlsx', 'pdf'] as const).map((fmt) => (
                  <button
                    key={fmt}
                    type="button"
                    disabled={exporting !== null}
                    onClick={() => void handleExport(fmt)}
                    className="inline-flex min-h-[42px] items-center gap-1 rounded border border-ink-strong bg-surface px-2.5 text-xs font-semibold text-ink hover:bg-surface-sunken"
                  >
                    {fmt === 'csv' && <FileSpreadsheet className="h-3.5 w-3.5 text-success-600" aria-hidden="true" />}
                    {fmt === 'xlsx' && <Download className="h-3.5 w-3.5 text-primary-ink" aria-hidden="true" />}
                    {fmt === 'pdf' && <Printer className="h-3.5 w-3.5 text-danger-600" aria-hidden="true" />}
                    {fmt.toUpperCase()}
                  </button>
                ))}
            </div>
          </div>
        </CardContent>
      </Card>

      <ErrorBanner message={error} />

      {loading && !daten ? (
        <Card variant="elevated">
          <CardContent>
            <Spinner size="md" />
          </CardContent>
        </Card>
      ) : daten ? (
        (() => {
          const uebersicht = daten.uebersicht;
          const kolonnen = safeArray(daten.kolonnen);
          const planErfuellungText = formatFixedOrDash(
            uebersicht?.plan_erfuellung_prozent,
            0,
            '%',
            'keine Plandaten',
          );
          const prodQuote = uebersicht?.produktivitaets_quote_prozent;
          return (
            <>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <KpiKarte
                  title="Produktivitätsquote"
                  value={formatFixedOrDash(prodQuote, 1, '%')}
                  hint={`Produktiv ${formatStunden(safeNumber(uebersicht?.produktiv_stunden))} · Intern ${formatStunden(safeNumber(uebersicht?.unproduktiv_stunden))}`}
                  tone={safeNumber(prodQuote) >= 75 ? 'green' : 'amber'}
                  icon={TrendingUp}
                />
                <KpiKarte
                  title="Plan-SOLL vs. Stempel-IST"
                  value={formatSaldo(safeNumber(uebersicht?.plan_ist_abweichung_stunden))}
                  hint={`Plan ${formatStunden(safeNumber(uebersicht?.plan_soll_stunden))} · Ist ${formatStunden(safeNumber(uebersicht?.stempel_ist_stunden))} (${planErfuellungText})`}
                  tone="blue"
                  icon={BarChart3}
                />
                <KpiKarte
                  title="Belegschaft & Kalender-SOLL"
                  value={`${safeNumber(uebersicht?.mitarbeiter_aktiv)} / ${safeNumber(uebersicht?.mitarbeiter_anzahl)}`}
                  hint={`Kalender-Soll ${formatStunden(safeNumber(uebersicht?.kalender_soll_stunden))} · Einsatzplan ${formatStunden(safeNumber(uebersicht?.einsatz_plan_stunden))}`}
                  tone="purple"
                  icon={Users}
                />
                <KpiKarte
                  title="Rückstellungs-Indikator"
                  value={formatFixedOrDash(uebersicht?.urlaub_rest_tage, 1, ' UT')}
                  hint={
                    daten.finanzen_sichtbar &&
                    typeof uebersicht?.rueckstellung_gesamt_eur === 'number' &&
                    Number.isFinite(uebersicht.rueckstellung_gesamt_eur)
                      ? `Zeitkonto ${formatStunden(safeNumber(uebersicht?.zeitkonto_saldo_stunden))} · ~${uebersicht.rueckstellung_gesamt_eur.toFixed(0)} €`
                      : `Zeitkonto-Saldo: ${formatStunden(safeNumber(uebersicht?.zeitkonto_saldo_stunden))}`
                  }
                  tone="amber"
                  icon={CalendarClock}
                />
              </div>

              <Card variant="elevated">
                <CardHeader>
                  <CardTitle>Kolonnen-Vergleich (Plan-SOLL, Stempel-IST &amp; Produktivität)</CardTitle>
                </CardHeader>
                <CardContent>
                  {kolonnen.length === 0 ? (
                    <EmptyState
                      title="Keine Kolonnendaten"
                      description="Im gewählten Zeitraum wurden keine Kolonnenbuchungen gefunden."
                      icon={Users}
                    />
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-xs">
                        <thead>
                          <tr className="border-b border-ink-border text-ink-muted">
                            <th className="py-2 pr-3 font-semibold">Kolonne</th>
                            <th className="py-2 pr-3 text-right font-semibold">MA</th>
                            <th className="py-2 pr-3 text-right font-semibold">Plan-SOLL</th>
                            <th className="py-2 pr-3 text-right font-semibold">Stempel-IST</th>
                            <th className="py-2 pr-3 text-right font-semibold">Abweichung</th>
                            <th className="py-2 text-right font-semibold">Produktivität</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-ink-border">
                          {kolonnen.map((k) => (
                            <tr key={k.kolonne_id ?? k.name} className="hover:bg-surface-sunken/50">
                              <td className="py-2 pr-3 font-medium text-ink">{k.name ?? '–'}</td>
                              <td className="py-2 pr-3 text-right tabular-nums">{safeNumber(k.mitarbeiter_anzahl)}</td>
                              <td className="py-2 pr-3 text-right tabular-nums">{formatStunden(safeNumber(k.plan_soll_stunden))}</td>
                              <td className="py-2 pr-3 text-right tabular-nums">{formatStunden(safeNumber(k.stempel_ist_stunden))}</td>
                              <td className="py-2 pr-3 text-right tabular-nums">{formatSaldo(safeNumber(k.plan_ist_abweichung_stunden))}</td>
                              <td className="py-2 text-right font-semibold tabular-nums">
                                {formatFixedOrDash(k.produktivitaets_quote_prozent, 1, '%')}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </CardContent>
              </Card>
            </>
          );
        })()
      ) : null}
    </div>
  );
};
