/**
 * FeldzeitStatistikPanel — Auswertung fuer Baustellenzeit, Fahrtzeit (bez./unbez.),
 * VMA, Uebernachtungen, 3-Monats-Frist (§ 9 Abs. 4a EStG) und GPS-Compliance.
 */
import React, { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, Car, Compass, Download, FileSpreadsheet, MapPin, Printer } from 'lucide-react';
import toast from 'react-hot-toast';
import { Card, CardContent, CardHeader, CardTitle, EmptyState, ErrorBanner, InlineAlert, Spinner } from '../common';
import { BmfStatusBanner } from '../bmf';
import { KpiKarte } from './KpiKarte';
import {
  fetchFeldzeitStatistik,
  saveEnterpriseExport,
  type FeldzeitStatistikResponse,
} from '../../services/enterpriseAnalyticsService';
import { getErrorMessage } from '../../services';
import { formatStunden } from '../../utils/analytics';
import { formatFixedOrDash, safeArray, safeNumber, useGuardedRequest } from './analyticsPanelGuards';

interface Props {
  canExport?: boolean;
  initialDaten?: FeldzeitStatistikResponse | null;
}

function localIso(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export const FeldzeitStatistikPanel: React.FC<Props> = ({ canExport = true, initialDaten }) => {
  const [von, setVon] = useState(() => {
    const d = new Date();
    return localIso(new Date(d.getFullYear(), d.getMonth(), 1));
  });
  const [bis, setBis] = useState(() => localIso(new Date()));
  const [userId, setUserId] = useState('');
  const [daten, setDaten] = useState<FeldzeitStatistikResponse | null>(initialDaten ?? null);
  const [loading, setLoading] = useState(initialDaten === undefined);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);
  const runGuarded = useGuardedRequest();

  const laden = useCallback(
    () =>
      runGuarded(
        (signal) =>
          fetchFeldzeitStatistik(
            {
              von_datum: von,
              bis_datum: bis,
              ...(userId ? { user_id: userId } : {}),
            },
            { signal },
          ),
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
    [runGuarded, von, bis, userId],
  );

  useEffect(() => {
    void laden();
  }, [laden]);

  const handleExport = async (fmt: 'csv' | 'xlsx' | 'pdf') => {
    setExporting(fmt);
    try {
      const name = await saveEnterpriseExport('/analytics/feldzeit', fmt, {
        von_datum: von,
        bis_datum: bis,
        user_id: userId || undefined,
      });
      toast.success(`Export gespeichert: ${name}`);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setExporting(null);
    }
  };

  const summe = daten?.summe;
  const gpsCompliance = daten?.gps_compliance;
  const warnungen = safeArray(daten?.dreimonatsfrist_warnungen);
  const mitarbeiter = safeArray(daten?.mitarbeiter);
  const fahrtGesamtStunden =
    safeNumber(summe?.fahrtzeit_bezahlt_stunden) + safeNumber(summe?.fahrtzeit_unbezahlt_stunden);
  const baustellenStunden = safeNumber(summe?.baustellenzeit_stunden);
  const fahrtAnteilPct =
    baustellenStunden + fahrtGesamtStunden > 0
      ? (fahrtGesamtStunden / (baustellenStunden + fahrtGesamtStunden)) * 100
      : 0;

  return (
    <div className="space-y-4" data-testid="feldzeit-panel">
      <Card variant="bordered">
        <CardContent className="py-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label htmlFor="fz-feld-von" className="mb-1 block text-xs font-medium text-ink-muted">
                Von
              </label>
              <input
                id="fz-feld-von"
                type="date"
                value={von}
                onChange={(e) => setVon(e.target.value)}
                className="min-h-[42px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
              />
            </div>
            <div>
              <label htmlFor="fz-feld-bis" className="mb-1 block text-xs font-medium text-ink-muted">
                Bis
              </label>
              <input
                id="fz-feld-bis"
                type="date"
                value={bis}
                onChange={(e) => setBis(e.target.value)}
                className="min-h-[42px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
              />
            </div>
            <div>
              <label htmlFor="fz-feld-ma" className="mb-1 block text-xs font-medium text-ink-muted">
                Mitarbeiter
              </label>
              <select
                id="fz-feld-ma"
                value={userId}
                onChange={(e) => setUserId(e.target.value)}
                className="min-h-[42px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
              >
                <option value="">Alle Mitarbeiter</option>
                {(safeArray(daten?.auswaehlbare_mitarbeiter)).map((m) => (
                  <option key={m.user_id} value={m.user_id}>
                    {m.name} {m.personalnummer ? `(#${m.personalnummer})` : ''}
                  </option>
                ))}
              </select>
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

      {daten?.bmf_aktualitaet && <BmfStatusBanner aktualitaet={daten.bmf_aktualitaet} />}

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
              title="Baustellenzeit"
              value={formatStunden(baustellenStunden)}
              hint={`${safeNumber(summe?.auftraege)} Aufträge · ${safeNumber(summe?.mitarbeiter)} Mitarbeiter`}
              tone="blue"
              icon={Compass}
            />
            <KpiKarte
              title="Fahrtzeit & Kilometer"
              value={formatStunden(fahrtGesamtStunden)}
              hint={`${formatFixedOrDash(summe?.kilometer, 0, ' km', '0 km')} · Anteil ${fahrtAnteilPct.toFixed(1)}% (bez. ${formatStunden(safeNumber(summe?.fahrtzeit_bezahlt_stunden))})`}
              tone="amber"
              icon={Car}
            />
            <KpiKarte
              title="VMA & Übernachtung"
              value={`${(safeNumber(summe?.vma_eur) + safeNumber(summe?.uebernachtung_eur)).toFixed(2)} €`}
              hint={`VMA ${safeNumber(summe?.vma_eur).toFixed(2)} € · ${safeNumber(summe?.uebernachtungen)} Übern. (${safeNumber(summe?.uebernachtung_eur).toFixed(2)} €)`}
              tone="purple"
              icon={AlertTriangle}
            />
            <KpiKarte
              title="GPS-Zonen-Compliance"
              value={formatFixedOrDash(gpsCompliance?.compliance_quote_prozent, 1, '%')}
              hint={`Grün ${safeNumber(gpsCompliance?.gruen)} · Gelb ${safeNumber(gpsCompliance?.gelb)} · Außerh. ${safeNumber(gpsCompliance?.rot)}`}
              tone={safeNumber(gpsCompliance?.rot) > 0 ? 'amber' : 'green'}
              icon={MapPin}
            />
          </div>

          {warnungen.length > 0 && (
            <InlineAlert variant="warning">
              <div className="space-y-1 text-xs">
                <strong>VMA 3-Monats-Frist-Warnung (§ 9 Abs. 4a EStG):</strong>
                <ul className="list-inside list-disc">
                  {warnungen.slice(0, 5).map((w) => (
                    <li key={`${w.user_id}-${w.auftrag_id}`}>
                      {w.name} @ {w.auftrag_name}: {w.frist_abgelaufen ? 'Frist abgelaufen' : `noch ${safeNumber(w.tage_bis_ablauf)} Tage`} (ab {w.vma_steuerpflichtig_ab ?? '–'} stpfl.)
                    </li>
                  ))}
                </ul>
              </div>
            </InlineAlert>
          )}

          <Card variant="elevated">
            <CardHeader>
              <CardTitle>Mitarbeiter-Aufschlüsselung Feldzeit &amp; Spesen</CardTitle>
            </CardHeader>
            <CardContent>
              {mitarbeiter.length === 0 ? (
                <EmptyState
                  title="Keine Feldzeitdaten im Zeitraum"
                  description="Im gewählten Filterbereich wurden keine Baustellen- oder Außendienstbuchungen gefunden."
                  icon={Car}
                />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-ink-border text-ink-muted">
                        <th className="py-2 pr-3 font-semibold">Mitarbeiter</th>
                        <th className="py-2 pr-3 text-right font-semibold">Baustelle</th>
                        <th className="py-2 pr-3 text-right font-semibold">Fahrt (bez. / unbez.)</th>
                        <th className="py-2 pr-3 text-right font-semibold">km</th>
                        <th className="py-2 pr-3 text-right font-semibold">VMA (8h/24h)</th>
                        <th className="py-2 pr-3 text-right font-semibold">Übern.</th>
                        <th className="py-2 text-right font-semibold">GPS</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-ink-border">
                      {mitarbeiter.map((m) => (
                        <tr key={m.user_id} className="hover:bg-surface-sunken/50">
                          <td className="py-2 pr-3 font-medium text-ink">
                            {m.name ?? '–'} {m.personalnummer ? <span className="text-ink-muted">(#{m.personalnummer})</span> : null}
                          </td>
                          <td className="py-2 pr-3 text-right tabular-nums">{formatStunden(safeNumber(m.baustellenzeit_stunden))}</td>
                          <td className="py-2 pr-3 text-right tabular-nums">
                            {formatStunden(safeNumber(m.fahrtzeit_bezahlt_stunden))} / {formatStunden(safeNumber(m.fahrtzeit_unbezahlt_stunden))}
                          </td>
                          <td className="py-2 pr-3 text-right tabular-nums">{formatFixedOrDash(m.kilometer, 1)}</td>
                          <td className="py-2 pr-3 text-right tabular-nums">
                            {formatFixedOrDash(m.vma_eur, 2, ' €')} ({safeNumber(m.vma_tage_8h)}/{safeNumber(m.vma_tage_24h)})
                          </td>
                          <td className="py-2 pr-3 text-right tabular-nums">
                            {safeNumber(m.uebernachtungen)} ({formatFixedOrDash(m.uebernachtung_eur, 2, ' €')})
                          </td>
                          <td className="py-2 text-right tabular-nums">{formatFixedOrDash(m.gps_compliance_prozent, 0, '%')}</td>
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
