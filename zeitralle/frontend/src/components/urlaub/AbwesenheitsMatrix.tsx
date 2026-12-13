/**
 * AbwesenheitsMatrix — Horizontale Mitarbeiter-Zeitachsen-Matrix
 *
 * - Feste linke Spalte (sticky) mit Mitarbeiter, Kolonne & Resturlaub
 * - Horizontal scrollbarer Tagesspiegel: 1 Woche | 2 Wochen | 4 Wochen | Monat
 * - Vor / Heute / Zurueck + Kolonnen-Filter
 * - Direkte Kollisions-Markierung im Spaltenkopf & an betroffenen Zellen
 * - Barrierefreie Legende fuer alle 5 Fehlzeit-Typen inkl. Lohn-Wertung (U, K, K0, ÜA, SF)
 */
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Calendar,
  ChevronLeft,
  ChevronRight,
  Clock,
  Filter,
  Users,
} from 'lucide-react';
import { ErrorBanner, Spinner } from '../common';
import { getErrorMessage } from '../../services';
import {
  getAbwesenheitsMatrix,
  type AbwesenheitsMatrixDaten,
  type MatrixEintrag,
  type MatrixKollision,
} from '../../services/urlaubskontoService';
import { FEHLZEIT_LEGENDE, fehlzeitStyleFuer } from '../../utils/fehlzeiten';

export type MatrixSpanne = '1w' | '2w' | '4w' | 'monat';

const SPANNEN: { key: MatrixSpanne; label: string }[] = [
  { key: '1w', label: '1 Woche' },
  { key: '2w', label: '2 Wochen' },
  { key: '4w', label: '4 Wochen' },
  { key: 'monat', label: 'Monat' },
];

const WOCHENTAGE = ['So', 'Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa'];
const MONATE = [
  'Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun',
  'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez',
];

function toIso(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

function parseIso(iso: string): Date {
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(y, m - 1, d);
}

function addDays(d: Date, n: number): Date {
  const copy = new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
  return copy;
}

function mondayOf(d: Date): Date {
  const day = d.getDay();
  const diff = day === 0 ? -6 : 1 - day;
  return addDays(d, diff);
}

function computeRange(anchor: Date, spanne: MatrixSpanne): { von: string; bis: string; label: string } {
  if (spanne === 'monat') {
    const start = new Date(anchor.getFullYear(), anchor.getMonth(), 1);
    const end = new Date(anchor.getFullYear(), anchor.getMonth() + 1, 0);
    return {
      von: toIso(start),
      bis: toIso(end),
      label: `${MONATE[start.getMonth()]} ${start.getFullYear()}`,
    };
  }
  const days = spanne === '1w' ? 7 : spanne === '2w' ? 14 : 28;
  const start = mondayOf(anchor);
  const end = addDays(start, days - 1);
  return {
    von: toIso(start),
    bis: toIso(end),
    label: `${String(start.getDate()).padStart(2, '0')}.${String(start.getMonth() + 1).padStart(2, '0')}. – ${String(end.getDate()).padStart(2, '0')}.${String(end.getMonth() + 1).padStart(2, '0')}.${end.getFullYear()}`,
  };
}

function stepAnchor(anchor: Date, spanne: MatrixSpanne, dir: -1 | 1): Date {
  if (spanne === 'monat') {
    return new Date(anchor.getFullYear(), anchor.getMonth() + dir, 1);
  }
  const step = spanne === '1w' ? 7 : spanne === '2w' ? 14 : 28;
  return addDays(anchor, dir * step);
}

interface Props {
  initialSpanne?: MatrixSpanne;
  compactTitle?: boolean;
}

export const AbwesenheitsMatrix: React.FC<Props> = ({
  initialSpanne = '2w',
  compactTitle = false,
}) => {
  const [spanne, setSpanne] = useState<MatrixSpanne>(initialSpanne);
  const [anchor, setAnchor] = useState<Date>(() => new Date());
  const [kolonneId, setKolonneId] = useState<string>('');
  const [daten, setDaten] = useState<AbwesenheitsMatrixDaten | null>(null);
  const [laden, setLaden] = useState(true);
  const [fehler, setFehler] = useState('');

  const range = useMemo(() => computeRange(anchor, spanne), [anchor, spanne]);
  const heuteIso = useMemo(() => toIso(new Date()), []);

  const fetchMatrix = useCallback(async () => {
    setLaden(true);
    setFehler('');
    try {
      const res = await getAbwesenheitsMatrix({
        von: range.von,
        bis: range.bis,
        kolonne_id: kolonneId || undefined,
      });
      setDaten(res);
    } catch (e) {
      setFehler(getErrorMessage(e));
    } finally {
      setLaden(false);
    }
  }, [range.von, range.bis, kolonneId]);

  useEffect(() => {
    void fetchMatrix();
  }, [fetchMatrix]);

  const kollisionByTag = useMemo(() => {
    const map = new Map<string, MatrixKollision[]>();
    for (const k of daten?.kollisionen ?? []) {
      const list = map.get(k.datum) ?? [];
      list.push(k);
      map.set(k.datum, list);
    }
    return map;
  }, [daten]);

  const feiertagByTag = useMemo(() => {
    const map = new Map<string, string>();
    for (const f of daten?.feiertage ?? []) {
      map.set(f.datum, f.bezeichnung);
    }
    return map;
  }, [daten]);

  const istBetriebsferien = useCallback(
    (tag: string) =>
      (daten?.betriebsferien ?? []).find((b) => b.von_datum <= tag && tag <= b.bis_datum) ?? null,
    [daten]
  );

  const eintragAmTag = (eintraege: MatrixEintrag[], tag: string): MatrixEintrag | null =>
    eintraege.find((e) => e.von_datum <= tag && tag <= e.bis_datum) ?? null;

  const kollisionenGesamt = daten?.kollisionen.length ?? 0;

  return (
    <section
      aria-labelledby="abwesenheits-matrix-heading"
      className="min-w-0 max-w-full overflow-hidden rounded-lg border border-ink-border bg-surface shadow-[0_1px_2px_rgba(0,0,0,0.05)]"
    >
      {/* Kopfleiste */}
      <div className="border-b border-ink-border bg-surface-sunken/60 px-4 py-3.5 sm:px-5">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <Calendar className="h-5 w-5 shrink-0 text-[#C2410C]" aria-hidden="true" />
              <h2
                id="abwesenheits-matrix-heading"
                className={compactTitle ? 'text-lg font-semibold text-ink' : 'text-xl font-semibold text-ink'}
              >
                Mitarbeiter-Zeitachsen-Matrix (Urlaub &amp; Fehlzeiten)
              </h2>
              {kollisionenGesamt > 0 && (
                <span className="inline-flex items-center gap-1 rounded border border-danger-600/30 bg-danger-50 px-2 py-0.5 text-xs font-semibold text-[#B91C1C]">
                  <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                  {kollisionenGesamt} {kollisionenGesamt === 1 ? 'Kollision' : 'Kollisionen'} im Zeitraum
                </span>
              )}
            </div>
            <p className="mt-0.5 text-xs text-ink-muted">
              Feste Mitarbeiterspalte links, Tage waagerecht scrollbar · Team-Kollisionen werden direkt markiert.
            </p>
          </div>

          {/* Zeitraum-Steuerung */}
          <div className="flex flex-wrap items-center gap-2">
            <div
              role="group"
              aria-label="Zeitraum wählen"
              className="inline-flex overflow-hidden rounded-md border border-ink-strong/60 bg-surface"
            >
              {SPANNEN.map((item) => (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => setSpanne(item.key)}
                  aria-pressed={spanne === item.key}
                  className={
                    spanne === item.key
                      ? 'min-h-[38px] bg-[#C2410C] px-2.5 py-1.5 text-xs font-semibold text-white transition-colors duration-150'
                      : 'min-h-[38px] bg-surface px-2.5 py-1.5 text-xs font-medium text-ink transition-colors duration-150 hover:bg-surface-sunken'
                  }
                >
                  {item.label}
                </button>
              ))}
            </div>

            <div className="inline-flex items-center gap-1 rounded-md border border-ink-strong/60 bg-surface p-0.5">
              <button
                type="button"
                aria-label="Vorheriger Zeitraum"
                onClick={() => setAnchor((a) => stepAnchor(a, spanne, -1))}
                className="flex min-h-[34px] min-w-[34px] items-center justify-center rounded text-ink transition-colors duration-150 hover:bg-surface-sunken"
              >
                <ChevronLeft className="h-4 w-4" aria-hidden="true" />
              </button>
              <button
                type="button"
                onClick={() => setAnchor(new Date())}
                className="min-h-[34px] rounded px-2.5 text-xs font-semibold text-ink transition-colors duration-150 hover:bg-surface-sunken"
              >
                Heute
              </button>
              <button
                type="button"
                aria-label="Nächster Zeitraum"
                onClick={() => setAnchor((a) => stepAnchor(a, spanne, 1))}
                className="flex min-h-[34px] min-w-[34px] items-center justify-center rounded text-ink transition-colors duration-150 hover:bg-surface-sunken"
              >
                <ChevronRight className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>

        {/* Zweite Zeile: Zeitraum-Label + Kolonnenfilter */}
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
          <span className="font-semibold text-ink tabular-nums">
            Zeitraum: {range.label}
          </span>
          {(daten?.kolonnen.length ?? 0) > 0 && (
            <label className="inline-flex items-center gap-1.5 text-ink-muted">
              <Filter className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Kolonne:</span>
              <select
                aria-label="Kolonne filtern"
                value={kolonneId}
                onChange={(e) => setKolonneId(e.target.value)}
                className="min-h-[34px] rounded border border-ink-strong/60 bg-surface px-2 py-1 text-xs font-medium text-ink"
              >
                <option value="">Alle Kolonnen</option>
                {(daten?.kolonnen ?? []).map((k) => (
                  <option key={k.id} value={k.id}>
                    {k.name}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
      </div>

      {/* Barrierefreie Legende aller 5 Fehlzeit-Typen + Lohn-Wertung */}
      <div className="border-b border-ink-border bg-surface-canvas/70 px-4 py-2.5 sm:px-5">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs">
          {FEHLZEIT_LEGENDE.map((item) => (
            <div key={item.gruppe} className="inline-flex items-center gap-1.5">
              <span
                className={`inline-flex min-w-[26px] items-center justify-center rounded border px-1.5 py-0.5 text-[11px] font-bold leading-none ${item.badgeClass}`}
              >
                {item.kuerzel}
              </span>
              <span className="font-medium text-ink">{item.label}</span>
              <span className="hidden text-ink-muted sm:inline">({item.lohnWertung})</span>
            </div>
          ))}
          <div className="inline-flex items-center gap-1.5 text-ink-muted">
            <span className="inline-flex items-center justify-center rounded border border-dashed border-ink-strong bg-surface px-1.5 py-0.5 text-[10px] font-semibold text-ink">
              Offen
            </span>
            <span>beantragt (noch nicht genehmigt)</span>
          </div>
        </div>
      </div>

      {/* Inhalt */}
      <div className="p-0">
        {fehler && (
          <div className="p-4">
            <ErrorBanner message={fehler} />
          </div>
        )}

        {laden && !daten ? (
          <div className="py-12">
            <Spinner size="md" />
          </div>
        ) : daten && daten.zeilen.length === 0 ? (
          <div className="flex flex-col items-center gap-2 py-10 text-center text-sm text-ink-muted">
            <Users className="h-6 w-6 text-[#8A8375]" aria-hidden="true" />
            <p>Keine Mitarbeiter in diesem Filterbereich.</p>
          </div>
        ) : daten ? (
          <div className="relative overflow-x-auto" data-testid="abwesenheits-matrix-scroll">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="bg-surface-sunken text-ink">
                  <th
                    scope="col"
                    className="sticky left-0 z-20 min-w-[164px] max-w-[210px] border-b border-r border-ink-border bg-surface-sunken px-3 py-2.5 text-xs font-semibold sm:min-w-[200px]"
                  >
                    Mitarbeiter / Kolonne
                  </th>
                  {daten.tage.map((tag) => {
                    const d = parseIso(tag);
                    const dow = d.getDay();
                    const isWeekend = dow === 0 || dow === 6;
                    const isHeute = tag === heuteIso;
                    const feiertag = feiertagByTag.get(tag);
                    const ferien = istBetriebsferien(tag);
                    const kols = kollisionByTag.get(tag) ?? [];
                    const hasKollision = kols.length > 0;
                    const tooltipParts = [
                      `${WOCHENTAGE[dow]}, ${String(d.getDate()).padStart(2, '0')}.${String(d.getMonth() + 1).padStart(2, '0')}.${d.getFullYear()}`,
                    ];
                    if (feiertag) tooltipParts.push(`Feiertag: ${feiertag}`);
                    if (ferien) tooltipParts.push(`Betriebsferien: ${ferien.bezeichnung}`);
                    if (hasKollision) {
                      tooltipParts.push(
                        ...kols.map(
                          (k) => `Kollision ${k.kolonne_name}: ${k.mitarbeiter_namen.join(', ')}`
                        )
                      );
                    }
                    return (
                      <th
                        key={tag}
                        scope="col"
                        title={tooltipParts.join(' · ')}
                        className={[
                          'min-w-[44px] border-b border-r border-ink-border/80 px-1 py-2 text-center font-medium tabular-nums',
                          isHeute ? 'bg-[#FDF0E7] text-[#9A3412] ring-1 ring-inset ring-[#C2410C]/40' : '',
                          !isHeute && isWeekend ? 'bg-surface-sunken/70 text-ink-muted' : '',
                          hasKollision ? 'bg-danger-50 text-[#B91C1C]' : '',
                        ].join(' ')}
                      >
                        <div className="text-[10px] font-medium leading-tight opacity-80">
                          {WOCHENTAGE[dow]}
                        </div>
                        <div className="text-xs font-semibold leading-tight">
                          {String(d.getDate()).padStart(2, '0')}.{String(d.getMonth() + 1).padStart(2, '0')}
                        </div>
                        {hasKollision && (
                          <div
                            className="mt-0.5 inline-flex items-center justify-center gap-0.5 rounded bg-[#B91C1C] px-1 py-0.5 text-[9px] font-bold leading-none text-white"
                            aria-label={`Kollision am ${tag}`}
                          >
                            <AlertTriangle className="h-2.5 w-2.5" aria-hidden="true" />
                            {kols.reduce((acc, k) => acc + k.anzahl, 0)}
                          </div>
                        )}
                        {!hasKollision && feiertag && (
                          <div className="mt-0.5 truncate text-[9px] font-semibold text-warning-600">
                            FT
                          </div>
                        )}
                        {!hasKollision && !feiertag && ferien && (
                          <div className="mt-0.5 truncate text-[9px] font-semibold text-ink-muted">
                            BF
                          </div>
                        )}
                      </th>
                    );
                  })}
                </tr>
              </thead>
              <tbody className="divide-y divide-ink-border">
                {daten.zeilen.map((zeile) => (
                  <tr key={zeile.user_id} className="bg-surface hover:bg-surface-canvas/70">
                    <th
                      scope="row"
                      className="sticky left-0 z-10 border-r border-ink-border bg-surface px-3 py-2 align-middle font-normal"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="min-w-0">
                          <div className="truncate font-semibold text-ink">{zeile.name}</div>
                          <div className="truncate text-[11px] text-ink-muted">
                            {zeile.kolonne_name ?? 'Verwaltung / ohne Kolonne'}
                          </div>
                        </div>
                        {zeile.urlaub_rest_tage !== null && (
                          <span
                            title="Verbleibende Urlaubstage im Jahr"
                            className="shrink-0 rounded border border-ink-border bg-surface-canvas px-1.5 py-0.5 text-[10px] font-semibold text-ink tabular-nums"
                          >
                            {zeile.urlaub_rest_tage.toFixed(1)} T
                          </span>
                        )}
                      </div>
                    </th>
                    {daten.tage.map((tag) => {
                      const d = parseIso(tag);
                      const isWeekend = d.getDay() === 0 || d.getDay() === 6;
                      const isHeute = tag === heuteIso;
                      const ferien = istBetriebsferien(tag);
                      const eintrag = eintragAmTag(zeile.eintraege, tag);
                      const kols = kollisionByTag.get(tag) ?? [];
                      const zelleKollidiert =
                        eintrag !== null &&
                        kols.some((k) => k.mitarbeiter_ids.includes(zeile.user_id));

                      if (!eintrag) {
                        return (
                          <td
                            key={tag}
                            className={[
                              'h-11 border-r border-ink-border/60 px-1 py-1 text-center',
                              isWeekend ? 'bg-surface-sunken/70' : '',
                              !isWeekend && ferien ? 'bg-surface-sunken/40' : '',
                              isHeute ? 'bg-[#FDF0E7]/40' : '',
                            ].join(' ')}
                            title={ferien ? `Betriebsferien: ${ferien.bezeichnung}` : undefined}
                          >
                            {ferien && !isWeekend ? (
                              <span className="text-[10px] font-medium text-ink-muted">BF</span>
                            ) : null}
                          </td>
                        );
                      }

                      const style = fehlzeitStyleFuer(eintrag.gruppe);
                      const isOffen = eintrag.status === 'offen';
                      const tooltip = [
                        `${zeile.name}: ${eintrag.label} (${eintrag.kuerzel})`,
                        `Lohn-Wertung: ${eintrag.lohn_wertung}`,
                        `Status: ${eintrag.status}`,
                        `${eintrag.von_datum} – ${eintrag.bis_datum}`,
                        eintrag.grund ? `Hinweis: ${eintrag.grund}` : null,
                        zelleKollidiert ? 'ACHTUNG: Team-Kollision an diesem Tag!' : null,
                      ]
                        .filter(Boolean)
                        .join('\n');

                      return (
                        <td
                          key={tag}
                          title={tooltip}
                          className={[
                            'h-11 border-r border-ink-border/60 px-1 py-1 text-center align-middle',
                            isWeekend ? 'bg-surface-sunken/70 opacity-60' : '',
                            zelleKollidiert ? 'bg-danger-50 ring-2 ring-inset ring-[#B91C1C]' : '',
                          ].join(' ')}
                        >
                          <span
                            className={[
                              'inline-flex min-w-[30px] items-center justify-center rounded border px-1.5 py-1 text-[11px] font-bold leading-none',
                              isOffen
                                ? 'border-dashed border-ink-strong bg-surface text-ink'
                                : style.badgeClass,
                            ].join(' ')}
                          >
                            {eintrag.kuerzel}
                          </span>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}

        {/* Direkte Kollisions-Zusammenfassung */}
        {daten && daten.kollisionen.length > 0 && (
          <div className="border-t border-ink-border bg-danger-50/70 px-4 py-3 sm:px-5">
            <div className="flex items-center gap-2 text-xs font-semibold text-[#B91C1C]">
              <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Erkannte Team- &amp; Vertreter-Kollisionen im sichtbaren Zeitraum</span>
            </div>
            <ul className="mt-2 grid grid-cols-1 gap-1.5 sm:grid-cols-2">
              {daten.kollisionen.slice(0, 8).map((k, idx) => (
                <li
                  key={`${k.datum}-${k.kolonne_name}-${idx}`}
                  className="flex items-center justify-between gap-2 rounded border border-danger-600/20 bg-surface px-2.5 py-1.5 text-xs"
                >
                  <span className="font-semibold text-ink tabular-nums">{k.datum}</span>
                  <span className="truncate text-ink-muted">
                    <strong className="text-ink">{k.kolonne_name}:</strong>{' '}
                    {k.mitarbeiter_namen.join(', ')}
                  </span>
                </li>
              ))}
            </ul>
            {daten.kollisionen.length > 8 && (
              <p className="mt-1.5 text-[11px] text-ink-muted">
                + {daten.kollisionen.length - 8} weitere Kollisionstage (siehe rote Spaltenköpfe oben).
              </p>
            )}
          </div>
        )}

        {daten && daten.kollisionen.length === 0 && (
          <div className="flex items-center gap-2 border-t border-ink-border bg-surface-canvas/50 px-4 py-2.5 text-xs text-success-600 sm:px-5">
            <Clock className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>Keine Team- oder Vertreter-Kollisionen im gewählten Zeitraum.</span>
          </div>
        )}
      </div>
    </section>
  );
};
