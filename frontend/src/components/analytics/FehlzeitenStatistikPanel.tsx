import React, { useCallback, useEffect, useState } from 'react';
import { Activity, Download, FileSpreadsheet, Printer, Users } from 'lucide-react';
import toast from 'react-hot-toast';
import { Card, CardContent, CardHeader, CardTitle, EmptyState, ErrorBanner, Spinner } from '../common';
import { EfzgHinweisSlot } from './EfzgHinweisSlot';
import {
  fetchFehlzeitenstatistik,
  getErrorMessage,
  savePortfolioExport,
  type FehlzeitenResponse,
} from '../../services';
import { EfzgUeberwachungBanner } from './EfzgUeberwachungBanner';
import { safeArray, safeNumber, useGuardedRequest } from './analyticsPanelGuards';

interface Props {
  canExport?: boolean;
  initialDaten?: FehlzeitenResponse | null;
}

function localIso(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export const FehlzeitenStatistikPanel: React.FC<Props> = ({ canExport = true, initialDaten }) => {
  const [von, setVon] = useState(() => `${new Date().getFullYear()}-01-01`);
  const [bis, setBis] = useState(() => localIso(new Date()));
  const [userId, setUserId] = useState('');
  const [kategorie, setKategorie] = useState<'alle' | 'urlaub' | 'krank' | 'ausgleich' | 'sonstige'>('alle');
  const [daten, setDaten] = useState<FehlzeitenResponse | null>(initialDaten ?? null);
  const [loading, setLoading] = useState(initialDaten === undefined);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);
  const runGuarded = useGuardedRequest();

  const laden = useCallback(
    () =>
      runGuarded(
        (signal) =>
          fetchFehlzeitenstatistik(
            {
              von_datum: von,
              bis_datum: bis,
              kategorie,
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
    [runGuarded, von, bis, userId, kategorie],
  );

  useEffect(() => {
    void laden();
  }, [laden]);

  const handleExport = async (fmt: 'csv' | 'xlsx' | 'pdf') => {
    setExporting(fmt);
    try {
      const name = await savePortfolioExport('/analytics/fehlzeiten', fmt, {
        von_datum: von,
        bis_datum: bis,
        kategorie,
        ...(userId ? { user_id: userId } : {}),
      });
      toast.success(`Export gespeichert: ${name}`);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setExporting(null);
    }
  };

  const zeitreihe = safeArray(daten?.zeitreihe);
  const mitarbeiter = safeArray(daten?.mitarbeiter);
  const summe = daten?.summe;
  const maxSerie = Math.max(
    1,
    ...zeitreihe.map(
      (z) =>
        safeNumber(z.urlaub_tage) +
        safeNumber(z.krank_tage) +
        safeNumber(z.fza_tage) +
        safeNumber(z.sonstige_tage),
    ),
  );
  const maxMitarbeiterPct = Math.max(
    10,
    ...mitarbeiter.map((x) => safeNumber(x.ausfall_quote_prozent)),
  );

  return (
    <div className="space-y-4" data-testid="fehlzeiten-panel">
      {/* Filterleiste */}
      <Card variant="bordered">
        <CardContent className="py-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <div>
              <label htmlFor="fz-von" className="mb-1 block text-xs font-medium text-ink-muted">
                Von
              </label>
              <input
                id="fz-von"
                type="date"
                value={von}
                onChange={(e) => setVon(e.target.value)}
                className="min-h-[42px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
              />
            </div>
            <div>
              <label htmlFor="fz-bis" className="mb-1 block text-xs font-medium text-ink-muted">
                Bis
              </label>
              <input
                id="fz-bis"
                type="date"
                value={bis}
                onChange={(e) => setBis(e.target.value)}
                className="min-h-[42px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
              />
            </div>
            <div>
              <label htmlFor="fz-ma" className="mb-1 block text-xs font-medium text-ink-muted">
                Mitarbeiter
              </label>
              <select
                id="fz-ma"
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
            <div>
              <label htmlFor="fz-kat" className="mb-1 block text-xs font-medium text-ink-muted">
                Fehlzeit-Kategorie
              </label>
              <select
                id="fz-kat"
                value={kategorie}
                onChange={(e) =>
                  setKategorie(e.target.value as 'alle' | 'urlaub' | 'krank' | 'ausgleich' | 'sonstige')
                }
                className="min-h-[42px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
              >
                <option value="alle">Alle Fehlzeiten</option>
                <option value="krank">Krank (mit &amp; ohne LFZ)</option>
                <option value="urlaub">Erholungsurlaub</option>
                <option value="ausgleich">Überstundenabbau (FZA)</option>
                <option value="sonstige">Sonstige (Sonderurlaub / Fortb.)</option>
              </select>
            </div>
            <div className="flex flex-wrap items-end gap-1.5">
              {canExport && (
                <>
                  <button
                    type="button"
                    disabled={exporting !== null}
                    onClick={() => void handleExport('csv')}
                    className="inline-flex min-h-[42px] items-center gap-1 rounded border border-ink-strong bg-surface px-2.5 text-xs font-semibold text-ink hover:bg-surface-sunken"
                  >
                    <FileSpreadsheet className="h-3.5 w-3.5 text-success-600" aria-hidden="true" />
                    CSV
                  </button>
                  <button
                    type="button"
                    disabled={exporting !== null}
                    onClick={() => void handleExport('xlsx')}
                    className="inline-flex min-h-[42px] items-center gap-1 rounded border border-ink-strong bg-surface px-2.5 text-xs font-semibold text-ink hover:bg-surface-sunken"
                  >
                    <Download className="h-3.5 w-3.5 text-primary-ink" aria-hidden="true" />
                    XLSX
                  </button>
                  <button
                    type="button"
                    disabled={exporting !== null}
                    onClick={() => void handleExport('pdf')}
                    className="inline-flex min-h-[42px] items-center gap-1 rounded border border-ink-strong bg-surface px-2.5 text-xs font-semibold text-ink hover:bg-surface-sunken"
                  >
                    <Printer className="h-3.5 w-3.5 text-danger-600" aria-hidden="true" />
                    PDF
                  </button>
                </>
              )}
            </div>
          </div>
        </CardContent>
      </Card>

      <ErrorBanner message={error} />

      {loading && !daten ? (
        <Spinner size="md" />
      ) : daten ? (
        <>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6">
            <Card variant="bordered">
              <CardContent className="py-3">
                <div className="text-[11px] text-ink-muted">Krankenquote</div>
                <div className="text-xl font-bold tabular-nums text-danger-600">
                  {safeNumber(summe?.krank_quote_prozent)} %
                </div>
              </CardContent>
            </Card>
            <Card variant="bordered">
              <CardContent className="py-3">
                <div className="text-[11px] text-ink-muted">Gesamt-Ausfallquote</div>
                <div className="text-xl font-bold tabular-nums text-ink">
                  {safeNumber(summe?.ausfall_quote_prozent)} %
                </div>
              </CardContent>
            </Card>
            <Card variant="bordered">
              <CardContent className="py-3">
                <div className="text-[11px] text-ink-muted">Krank mit LFZ</div>
                <div className="text-xl font-bold tabular-nums text-danger-600">
                  {safeNumber(summe?.krank_lfz_tage)} Tage
                </div>
              </CardContent>
            </Card>
            <Card variant="bordered">
              <CardContent className="py-3">
                <div className="text-[11px] text-ink-muted">Krank ohne LFZ (&gt;6 W.)</div>
                <div className="text-xl font-bold tabular-nums text-ink">
                  {safeNumber(summe?.krank_ohne_lfz_tage)} Tage
                </div>
              </CardContent>
            </Card>
            <Card variant="bordered">
              <CardContent className="py-3">
                <div className="text-[11px] text-ink-muted">Urlaub</div>
                <div className="text-xl font-bold tabular-nums text-success-600">
                  {safeNumber(summe?.urlaub_tage)} Tage
                </div>
              </CardContent>
            </Card>
            <Card variant="bordered">
              <CardContent className="py-3">
                <div className="text-[11px] text-ink-muted">ÜA / Sonstige</div>
                <div className="text-xl font-bold tabular-nums text-ink">
                  {safeNumber(summe?.fza_tage) + safeNumber(summe?.sonstige_tage)} Tage
                </div>
              </CardContent>
            </Card>
          </div>

          <EfzgUeberwachungBanner ueberwachung={daten.efzg_ueberwachung} />

          {/* Aussagekräftige SVG-Diagramme: Monatsverlauf + Mitarbeiter-Ausfallquoten */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Card variant="elevated">
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Activity className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                  Fehlzeiten-Verlauf nach Monaten (Tage gestapelt)
                </CardTitle>
              </CardHeader>
              <CardContent>
                {zeitreihe.length === 0 ? (
                  <p className="text-xs text-ink-muted">Keine Fehlzeiten im Zeitraum.</p>
                ) : (
                  <>
                    <div className="mb-2 flex flex-wrap gap-3 text-[11px] text-ink-muted">
                      <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-sm bg-[#15803D]" />Urlaub</span>
                      <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-sm bg-[#B91C1C]" />Krank</span>
                      <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-sm bg-[#C2410C]" />ÜA/FZA</span>
                      <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-sm bg-[#64748B]" />Sonstige</span>
                    </div>
                    <svg role="img" aria-label="Fehlzeiten Monatsverlauf" viewBox="0 0 460 190" className="h-auto w-full">
                      {zeitreihe.map((pt, i) => {
                        const colW = Math.min(34, Math.floor(420 / Math.max(1, zeitreihe.length)) - 6);
                        const x = 18 + i * (420 / Math.max(1, zeitreihe.length));
                        const base = 160;
                        const scale = 135 / maxSerie;
                        const hU = safeNumber(pt.urlaub_tage) * scale;
                        const hK = safeNumber(pt.krank_tage) * scale;
                        const hF = safeNumber(pt.fza_tage) * scale;
                        const hS = safeNumber(pt.sonstige_tage) * scale;
                        return (
                          <g key={pt.label}>
                            <rect x={x} y={base - hU} width={colW} height={hU} fill="#15803D" />
                            <rect x={x} y={base - hU - hK} width={colW} height={hK} fill="#B91C1C" />
                            <rect x={x} y={base - hU - hK - hF} width={colW} height={hF} fill="#C2410C" />
                            <rect x={x} y={base - hU - hK - hF - hS} width={colW} height={hS} fill="#64748B" />
                            <text x={x + colW / 2} y={176} textAnchor="middle" fontSize={9.5} fill="currentColor">
                              {pt.label}
                            </text>
                          </g>
                        );
                      })}
                    </svg>
                  </>
                )}
              </CardContent>
            </Card>

            <Card variant="elevated">
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Users className="h-4 w-4 text-primary-ink" aria-hidden="true" />
                  Kranken- &amp; Ausfallquote je Mitarbeiter (%)
                </CardTitle>
              </CardHeader>
              <CardContent>
                {mitarbeiter.length === 0 ? (
                  <EmptyState
                    title="Keine Mitarbeiterdaten"
                    description="Im gewählten Filterbereich liegen keine Mitarbeiter-Fehlzeiten vor."
                    icon={Users}
                  />
                ) : (
                  <svg
                    role="img"
                    aria-label="Krankenquote je Mitarbeiter"
                    viewBox={`0 0 460 ${Math.max(90, mitarbeiter.length * 26 + 16)}`}
                    className="h-auto w-full"
                  >
                    {mitarbeiter.map((m, idx) => {
                      const y = 8 + idx * 26;
                      const krankPct = safeNumber(m.krank_quote_prozent);
                      const ausfallPct = safeNumber(m.ausfall_quote_prozent);
                      const kW = Math.min(220, (krankPct / maxMitarbeiterPct) * 220);
                      const totalW = Math.min(220, (ausfallPct / maxMitarbeiterPct) * 220);
                      return (
                        <g key={m.user_id}>
                          <text x={0} y={y + 12} fontSize={10.5} fill="currentColor">
                            {(m.name ?? '–').slice(0, 22)}
                          </text>
                          <rect x={160} y={y + 3} width={totalW} height={11} rx={2} fill="#CBD5E1" />
                          <rect x={160} y={y + 3} width={kW} height={11} rx={2} fill="#B91C1C" />
                          <text x={388} y={y + 12} fontSize={10} fill="currentColor" className="tabular-nums">
                            {krankPct}% / {ausfallPct}%
                          </text>
                        </g>
                      );
                    })}
                  </svg>
                )}
              </CardContent>
            </Card>
          </div>

          <EfzgHinweisSlot
            krankOhneLfzTage={safeNumber(summe?.krank_ohne_lfz_tage)}
            betroffeneNamen={mitarbeiter
              .filter((m) => safeNumber(m.krank_ohne_lfz_tage) > 0)
              .map((m) => m.name ?? '–')}
            zeitraumLabel={`${von} bis ${bis}`}
          />

          {/* Detailtabelle */}
          <Card variant="bordered">
            <CardContent className="overflow-x-auto py-3">
              <table className="min-w-full text-xs">
                <thead className="bg-surface-sunken text-[11px] uppercase text-ink-muted">
                  <tr>
                    <th className="px-2 py-2 text-left whitespace-nowrap">Mitarbeiter</th>
                    <th className="px-2 py-2 text-right whitespace-nowrap">Urlaub (T)</th>
                    <th className="px-2 py-2 text-right whitespace-nowrap">Krank LFZ (T)</th>
                    <th className="px-2 py-2 text-right whitespace-nowrap">Krank o. LFZ (T)</th>
                    <th className="px-2 py-2 text-right whitespace-nowrap">ÜA / FZA (T)</th>
                    <th className="px-2 py-2 text-right whitespace-nowrap">Krank %</th>
                    <th className="px-2 py-2 text-right whitespace-nowrap">Ausfall %</th>
                    <th className="px-2 py-2 text-right whitespace-nowrap" title="Bradford-Faktor (Episoden² × Krankheitstage)">Bradford</th>
                  </tr>
                </thead>
                <tbody>
                  {mitarbeiter.map((m) => (
                    <tr key={m.user_id} className="border-t border-ink-border/70">
                      <td className="px-2 py-1.5 font-medium text-ink whitespace-nowrap">{m.name ?? '–'}</td>
                      <td className="px-2 py-1.5 text-right tabular-nums whitespace-nowrap">{safeNumber(m.urlaub_tage)}</td>
                      <td className="px-2 py-1.5 text-right tabular-nums text-danger-600 whitespace-nowrap">{safeNumber(m.krank_lfz_tage)}</td>
                      <td className="px-2 py-1.5 text-right tabular-nums whitespace-nowrap">{safeNumber(m.krank_ohne_lfz_tage)}</td>
                      <td className="px-2 py-1.5 text-right tabular-nums whitespace-nowrap">{safeNumber(m.fza_tage)}</td>
                      <td className="px-2 py-1.5 text-right font-semibold tabular-nums whitespace-nowrap">{safeNumber(m.krank_quote_prozent)} %</td>
                      <td className="px-2 py-1.5 text-right tabular-nums whitespace-nowrap">{safeNumber(m.ausfall_quote_prozent)} %</td>
                      <td className="px-2 py-1.5 text-right tabular-nums whitespace-nowrap">{safeNumber(m.bradford_faktor)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>
        </>
      ) : null}
    </div>
  );
};
