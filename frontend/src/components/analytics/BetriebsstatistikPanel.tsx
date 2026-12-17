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
  fetchBetriebsstatistik,
  saveEnterpriseExport,
  type BetriebsstatistikResponse,
} from '../../services/enterpriseAnalyticsService';
import { getErrorMessage } from '../../services';
import { formatSaldo, formatStunden } from '../../utils/analytics';

interface Props {
  canExport?: boolean;
}

function localIso(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export const BetriebsstatistikPanel: React.FC<Props> = ({ canExport = true }) => {
  const [von, setVon] = useState(() => `${new Date().getFullYear()}-01-01`);
  const [bis, setBis] = useState(() => localIso(new Date()));
  const [daten, setDaten] = useState<BetriebsstatistikResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);

  const laden = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchBetriebsstatistik({ von_datum: von, bis_datum: bis });
      setDaten(res);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [von, bis]);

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
                    {fmt === 'xlsx' && <Download className="h-3.5 w-3.5 text-primary-600" aria-hidden="true" />}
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
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <KpiKarte
              title="Produktivitätsquote"
              value={`${daten.uebersicht.produktivitaets_quote_prozent.toFixed(1)}%`}
              hint={`Produktiv ${formatStunden(daten.uebersicht.produktiv_stunden)} · Intern ${formatStunden(daten.uebersicht.unproduktiv_stunden)}`}
              tone={daten.uebersicht.produktivitaets_quote_prozent >= 75 ? 'green' : 'amber'}
              icon={TrendingUp}
            />
            <KpiKarte
              title="Plan-SOLL vs. Stempel-IST"
              value={formatSaldo(daten.uebersicht.plan_ist_abweichung_stunden)}
              hint={`Plan ${formatStunden(daten.uebersicht.plan_soll_stunden)} · Ist ${formatStunden(daten.uebersicht.stempel_ist_stunden)} (${daten.uebersicht.plan_erfuellung_prozent.toFixed(0)}%)`}
              tone="blue"
              icon={BarChart3}
            />
            <KpiKarte
              title="Belegschaft & Kalender-SOLL"
              value={`${daten.uebersicht.mitarbeiter_aktiv} / ${daten.uebersicht.mitarbeiter_anzahl}`}
              hint={`Kalender-Soll ${formatStunden(daten.uebersicht.kalender_soll_stunden)} · Einsatzplan ${formatStunden(daten.uebersicht.einsatz_plan_stunden)}`}
              tone="purple"
              icon={Users}
            />
            <KpiKarte
              title="Rückstellungs-Indikator"
              value={`${daten.uebersicht.urlaub_rest_tage.toFixed(1)} UT`}
              hint={
                daten.finanzen_sichtbar && daten.uebersicht.rueckstellung_gesamt_eur !== null
                  ? `Zeitkonto ${formatStunden(daten.uebersicht.zeitkonto_saldo_stunden)} · ~${daten.uebersicht.rueckstellung_gesamt_eur.toFixed(0)} €`
                  : `Zeitkonto-Saldo: ${formatStunden(daten.uebersicht.zeitkonto_saldo_stunden)}`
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
              {daten.kolonnen.length === 0 ? (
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
                      {daten.kolonnen.map((k) => (
                        <tr key={k.kolonne_id ?? k.name} className="hover:bg-surface-sunken/50">
                          <td className="py-2 pr-3 font-medium text-ink">{k.name}</td>
                          <td className="py-2 pr-3 text-right tabular-nums">{k.mitarbeiter_anzahl}</td>
                          <td className="py-2 pr-3 text-right tabular-nums">{formatStunden(k.plan_soll_stunden)}</td>
                          <td className="py-2 pr-3 text-right tabular-nums">{formatStunden(k.stempel_ist_stunden)}</td>
                          <td className="py-2 pr-3 text-right tabular-nums">{formatSaldo(k.plan_ist_abweichung_stunden)}</td>
                          <td className="py-2 text-right font-semibold tabular-nums">
                            {k.produktivitaets_quote_prozent.toFixed(1)}%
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
      ) : null}
    </div>
  );
};
