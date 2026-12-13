import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  Briefcase,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Download,
  FileSpreadsheet,
  FileText,
  Globe2,
  Printer,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { Card, CardContent, CardHeader, CardTitle, ErrorBanner, Spinner } from '../common';
import {
  fetchLeistungsnachweis,
  fetchVmaPauschalen,
  getErrorMessage,
  savePortfolioExport,
  type LeistungsnachweisResponse,
  type VmaPauschaleLand,
} from '../../services';
import { formatStunden } from '../../utils/analytics';

interface Props {
  initialAuftragId?: string;
  canExport?: boolean;
}

function localIso(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export const LeistungsnachweisPanel: React.FC<Props> = ({
  initialAuftragId = '',
  canExport = true,
}) => {
  const [von, setVon] = useState(() => {
    const d = new Date();
    return localIso(new Date(d.getFullYear(), d.getMonth(), 1));
  });
  const [bis, setBis] = useState(() => localIso(new Date()));
  const [bereich, setBereich] = useState<'laufend' | 'abgeschlossen' | 'alle'>('laufend');
  const [modus, setModus] = useState<'kompakt' | 'detail'>('detail');
  const [auftragId, setAuftragId] = useState(initialAuftragId);
  const [userId, setUserId] = useState('');
  const [daten, setDaten] = useState<LeistungsnachweisResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);
  const [showBmfTable, setShowBmfTable] = useState(false);
  const [bmfRows, setBmfRows] = useState<VmaPauschaleLand[]>([]);

  useEffect(() => {
    if (initialAuftragId) setAuftragId(initialAuftragId);
  }, [initialAuftragId]);

  const laden = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchLeistungsnachweis({
        von_datum: von,
        bis_datum: bis,
        bereich,
        modus,
        ...(auftragId ? { auftrag_id: auftragId } : {}),
        ...(userId ? { user_id: userId } : {}),
      });
      setDaten(res);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [von, bis, bereich, modus, auftragId, userId]);

  useEffect(() => {
    void laden();
  }, [laden]);

  const loadBmf = async () => {
    if (!showBmfTable && bmfRows.length === 0) {
      try {
        const res = await fetchVmaPauschalen();
        setBmfRows(res.pauschalen);
      } catch {
        // ignore secondary error
      }
    }
    setShowBmfTable((v) => !v);
  };

  const handleExport = async (fmt: 'csv' | 'xlsx' | 'pdf') => {
    setExporting(fmt);
    try {
      const name = await savePortfolioExport('/analytics/leistungsnachweis', fmt, {
        von_datum: von,
        bis_datum: bis,
        bereich,
        modus,
        ...(auftragId ? { auftrag_id: auftragId } : {}),
        ...(userId ? { user_id: userId } : {}),
      });
      toast.success(`Export gespeichert: ${name}`);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setExporting(null);
    }
  };

  const maxH = Math.max(
    1,
    ...(daten?.auftraege.map((o) => Math.max(o.ist_stunden, o.budget_stunden ?? 0)) ?? [1])
  );

  return (
    <div className="space-y-4" data-testid="leistungsnachweis-panel">
      {/* Filterleiste */}
      <Card variant="bordered">
        <CardContent className="space-y-3 py-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
            <div>
              <label htmlFor="ln-von" className="mb-1 block text-xs font-medium text-ink-muted">
                Von
              </label>
              <input
                id="ln-von"
                type="date"
                value={von}
                onChange={(e) => setVon(e.target.value)}
                className="min-h-[42px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
              />
            </div>
            <div>
              <label htmlFor="ln-bis" className="mb-1 block text-xs font-medium text-ink-muted">
                Bis
              </label>
              <input
                id="ln-bis"
                type="date"
                value={bis}
                onChange={(e) => setBis(e.target.value)}
                className="min-h-[42px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
              />
            </div>
            <div>
              <label htmlFor="ln-bereich" className="mb-1 block text-xs font-medium text-ink-muted">
                Bereich / Status
              </label>
              <select
                id="ln-bereich"
                value={bereich}
                onChange={(e) => setBereich(e.target.value as 'laufend' | 'abgeschlossen' | 'alle')}
                className="min-h-[42px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
              >
                <option value="laufend">Laufende Aufträge</option>
                <option value="abgeschlossen">Abgeschlossene Aufträge</option>
                <option value="alle">Alle Aufträge</option>
              </select>
            </div>
            <div>
              <label htmlFor="ln-ma" className="mb-1 block text-xs font-medium text-ink-muted">
                Mitarbeiter
              </label>
              <select
                id="ln-ma"
                value={userId}
                onChange={(e) => setUserId(e.target.value)}
                className="min-h-[42px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
              >
                <option value="">Alle Mitarbeiter</option>
                {(daten?.auswaehlbare_mitarbeiter ?? []).map((m) => (
                  <option key={m.user_id} value={m.user_id}>
                    {m.name} {m.personalnummer ? `(#${m.personalnummer})` : ''}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="ln-modus" className="mb-1 block text-xs font-medium text-ink-muted">
                Auswertungstiefe
              </label>
              <select
                id="ln-modus"
                value={modus}
                onChange={(e) => setModus(e.target.value as 'kompakt' | 'detail')}
                className="min-h-[42px] w-full rounded-md border border-ink-border bg-surface px-2.5 text-xs text-ink"
              >
                <option value="detail">Detailauswertung (Leistung / Team)</option>
                <option value="kompakt">Kompaktauswertung (Summen)</option>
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
                    <Download className="h-3.5 w-3.5 text-primary-600" aria-hidden="true" />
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

          {auftragId && (
            <div className="flex items-center justify-between rounded bg-primary-50 px-3 py-1.5 text-xs text-primary-800">
              <span>Gefiltert auf einen konkreten Auftrag.</span>
              <button
                type="button"
                onClick={() => setAuftragId('')}
                className="font-semibold underline"
              >
                Filter aufheben (alle im Bereich)
              </button>
            </div>
          )}
        </CardContent>
      </Card>

      {/* BMF Aktualitäts-Hinweis & Ländersätze (VMA + Übernachtung) */}
      {daten?.bmf_aktualitaet && (
        <div
          className={`rounded-lg border px-4 py-3 text-xs ${
            daten.bmf_aktualitaet.veraltet
              ? 'border-warning-600/40 bg-warning-50 text-ink'
              : 'border-ink-border bg-surface-canvas text-ink-muted'
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="flex items-center gap-1.5 font-medium text-ink">
              <Globe2 className="h-4 w-4 text-primary-600" aria-hidden="true" />
              {daten.bmf_aktualitaet.warnung}
            </span>
            <button
              type="button"
              onClick={() => void loadBmf()}
              className="inline-flex items-center gap-1 font-semibold text-primary-700 hover:underline"
            >
              BMF In-/Auslandspauschalen ({daten.bmf_aktualitaet.stand_jahr})
              {showBmfTable ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            </button>
          </div>
          {showBmfTable && bmfRows.length > 0 && (
            <div className="mt-3 overflow-x-auto border-t border-ink-border pt-2">
              <table className="min-w-full text-[11px]">
                <thead>
                  <tr className="text-left text-ink-muted">
                    <th className="py-1 pr-3">Land / Stadt</th>
                    <th className="py-1 pr-3 text-right">VMA ≥24h</th>
                    <th className="py-1 pr-3 text-right">VMA ≥8h / An-/Abreise</th>
                    <th className="py-1 text-right">Übernachtung (BMF)</th>
                  </tr>
                </thead>
                <tbody>
                  {bmfRows.slice(0, 12).map((r) => (
                    <tr key={r.code} className="border-t border-ink-border/50">
                      <td className="py-1 pr-3 font-medium text-ink">
                        {r.land}
                        {r.stadt ? ` · ${r.stadt}` : ''}
                      </td>
                      <td className="py-1 pr-3 text-right tabular-nums">{r.vma_24h_eur} €</td>
                      <td className="py-1 pr-3 text-right tabular-nums">{r.vma_8h_eur} €</td>
                      <td className="py-1 text-right tabular-nums">{r.uebernachtung_eur} €</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      <ErrorBanner message={error} />

      {loading && !daten ? (
        <Spinner size="md" />
      ) : daten ? (
        <>
          {/* Summenkarten */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            <Card variant="bordered">
              <CardContent className="py-3">
                <div className="text-[11px] text-ink-muted">Aufträge</div>
                <div className="text-xl font-bold tabular-nums text-ink">{daten.summe.auftraege}</div>
              </CardContent>
            </Card>
            <Card variant="bordered">
              <CardContent className="py-3">
                <div className="text-[11px] text-ink-muted">Budget (Vor-Kalk.)</div>
                <div className="text-xl font-bold tabular-nums text-ink">
                  {formatStunden(daten.summe.budget_stunden)}
                </div>
              </CardContent>
            </Card>
            <Card variant="bordered">
              <CardContent className="py-3">
                <div className="text-[11px] text-ink-muted">Ist gesamt</div>
                <div className="text-xl font-bold tabular-nums text-primary-700">
                  {formatStunden(daten.summe.ist_stunden)}
                </div>
              </CardContent>
            </Card>
            <Card variant="bordered">
              <CardContent className="py-3">
                <div className="text-[11px] text-ink-muted">Produktiv-Quote</div>
                <div className="text-xl font-bold tabular-nums text-success-600">
                  {daten.summe.produktivitaet_prozent} %
                </div>
              </CardContent>
            </Card>
            <Card variant="bordered">
              <CardContent className="py-3">
                <div className="text-[11px] text-ink-muted">VMA &amp; Übernachtung</div>
                <div className="text-base font-bold tabular-nums text-ink">
                  {(daten.summe.vma_eur + daten.summe.uebernachtung_eur).toFixed(2)} €
                </div>
              </CardContent>
            </Card>
            {daten.finanzen_sichtbar && daten.summe.lohnkosten_eur !== null && (
              <Card variant="bordered">
                <CardContent className="py-3">
                  <div className="text-[11px] text-ink-muted">Lohnkosten (Nachkalk.)</div>
                  <div className="text-base font-bold tabular-nums text-ink">
                    {daten.summe.lohnkosten_eur.toFixed(2)} €
                  </div>
                </CardContent>
              </Card>
            )}
          </div>

          {/* Aussagekräftiges SVG-Diagramm: Soll-Budget vs. Produktive & Unproduktive Ist-Stunden */}
          {daten.auftraege.length > 0 && (
            <Card variant="elevated">
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Briefcase className="h-4 w-4 text-primary-600" aria-hidden="true" />
                    Budget-Vergleich &amp; Produktivität je Auftrag (SVG)
                  </CardTitle>
                  <div className="flex flex-wrap items-center gap-3 text-[11px] text-ink-muted">
                    <span className="inline-flex items-center gap-1">
                      <span className="h-2.5 w-2.5 rounded-sm bg-slate-300" />
                      Soll-Budget
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <span className="h-2.5 w-2.5 rounded-sm bg-primary-600" />
                      Produktiv
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <span className="h-2.5 w-2.5 rounded-sm bg-amber-600" />
                      Unproduktiv / Rüstzeit
                    </span>
                  </div>
                </div>
              </CardHeader>
              <CardContent>
                <svg
                  role="img"
                  aria-label="Soll-Budget und Ist-Stunden je Auftrag"
                  viewBox={`0 0 720 ${Math.max(80, daten.auftraege.length * 36 + 20)}`}
                  className="h-auto w-full"
                >
                  {daten.auftraege.map((o, i) => {
                    const y = 12 + i * 36;
                    const barW = 410;
                    const sollW = o.budget_stunden ? Math.min(barW, (o.budget_stunden / maxH) * barW) : 0;
                    const prodW = (o.produktiv_stunden / maxH) * barW;
                    const unprodW = (o.unproduktiv_stunden / maxH) * barW;
                    return (
                      <g key={o.auftrag_id}>
                        <text x={0} y={y + 11} fontSize={11} fontWeight="600" fill="currentColor">
                          {(o.nummer ? `${o.nummer} ` : '') + o.name.slice(0, 26)}
                        </text>
                        {sollW > 0 && (
                          <rect x={220} y={y + 2} width={sollW} height={18} rx={3} fill="#CBD5E1" opacity={0.6} />
                        )}
                        <rect
                          x={220}
                          y={y + 5}
                          width={prodW}
                          height={12}
                          rx={2}
                          fill={o.soll_ist_status === 'ueberschritten' ? '#B91C1C' : '#2563EB'}
                        />
                        {unprodW > 0 && (
                          <rect x={220 + prodW} y={y + 5} width={unprodW} height={12} rx={2} fill="#D97706" />
                        )}
                        <text x={638} y={y + 15} fontSize={10.5} fill="currentColor" className="tabular-nums">
                          {o.ist_stunden.toFixed(1)}h {o.budget_stunden ? `/ ${o.budget_stunden.toFixed(0)}h` : ''}
                        </text>
                      </g>
                    );
                  })}
                </svg>
              </CardContent>
            </Card>
          )}

          {/* Auftrags-Karten */}
          <div className="space-y-3">
            {daten.auftraege.map((o) => (
              <Card key={o.auftrag_id} variant="bordered">
                <CardContent className="space-y-3 py-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-base font-semibold text-ink">
                          {o.name} {o.nummer ? `(${o.nummer})` : ''}
                        </span>
                        <span
                          className={`inline-flex items-center gap-1 rounded px-2 py-0.5 text-xs font-medium ${
                            o.soll_ist_status === 'ueberschritten'
                              ? 'bg-red-100 text-red-800'
                              : o.soll_ist_status === 'achtung'
                                ? 'bg-amber-100 text-amber-800'
                                : 'bg-green-100 text-green-800'
                          }`}
                        >
                          {o.soll_ist_status === 'im_plan' ? (
                            <CheckCircle2 className="h-3 w-3" />
                          ) : (
                            <AlertTriangle className="h-3 w-3" />
                          )}
                          {o.auslastung_prozent !== null ? `${o.auslastung_prozent} % Budget` : 'Ohne Budget'}
                        </span>
                      </div>
                      <p className="text-xs text-ink-muted">
                        {o.kunde ?? 'Intern'} {o.kolonne_name ? `· ${o.kolonne_name}` : ''} ·{' '}
                        {o.buchungen_anzahl} Buchungen · {o.regieberichte_signiert}/{o.regieberichte_gesamt}{' '}
                        Bautagesberichte signiert
                        {o.uebernachtungen > 0
                          ? ` · ${o.uebernachtungen} Übernachtung(en) (${o.uebernachtung_eur.toFixed(2)} €) + VMA ${o.vma_eur.toFixed(2)} €`
                          : ''}
                      </p>
                    </div>
                    <div className="text-right tabular-nums">
                      <div className="text-sm font-bold text-ink">
                        {o.ist_stunden.toFixed(2)} Std Ist
                      </div>
                      <div className="text-xs text-ink-muted">
                        {o.produktiv_stunden.toFixed(1)}h prod. · {o.unproduktiv_stunden.toFixed(1)}h unprod.
                      </div>
                    </div>
                  </div>

                  {modus === 'detail' && (o.leistungen?.length || o.mitarbeiter?.length) ? (
                    <div className="grid grid-cols-1 gap-3 border-t border-ink-border pt-3 text-xs md:grid-cols-2">
                      {o.leistungen && o.leistungen.length > 0 && (
                        <div>
                          <div className="mb-1 font-semibold text-ink">Tätigkeiten / LV-Positionen</div>
                          <ul className="space-y-1">
                            {o.leistungen.map((l) => (
                              <li key={l.bezeichnung} className="flex justify-between gap-2 text-ink-muted">
                                <span className="truncate">{l.bezeichnung}</span>
                                <span className="shrink-0 font-medium tabular-nums text-ink">
                                  {l.ist_stunden.toFixed(1)}h ({l.buchungen}×)
                                </span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}
                      {o.mitarbeiter && o.mitarbeiter.length > 0 && (
                        <div>
                          <div className="mb-1 font-semibold text-ink">Beteiligte Mitarbeiter</div>
                          <ul className="space-y-1">
                            {o.mitarbeiter.map((m) => (
                              <li key={m.name} className="flex justify-between gap-2 text-ink-muted">
                                <span>{m.name}</span>
                                <span className="font-medium tabular-nums text-ink">
                                  {m.ist_stunden.toFixed(1)}h ({m.buchungen}×)
                                </span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  ) : null}
                </CardContent>
              </Card>
            ))}
          </div>
        </>
      ) : (
        <div className="flex items-center gap-2 rounded-lg border border-ink-border bg-surface p-4 text-sm text-ink-muted">
          <FileText className="h-4 w-4" /> Keine Leistungsdaten im gewählten Zeitraum.
        </div>
      )}
    </div>
  );
};
