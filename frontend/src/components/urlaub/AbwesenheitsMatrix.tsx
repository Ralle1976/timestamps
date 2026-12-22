/**
 * AbwesenheitsMatrix — Horizontale Mitarbeiter-Zeitachsen-Matrix
 *
 * - Feste linke Spalte (sticky) mit Mitarbeiter, Kolonne & Resturlaub
 * - Horizontal scrollbarer Tagesspiegel: 1 Woche | 2 Wochen | 4 Wochen | Monat
 * - Vor / Heute / Zurueck + Kolonnen-Filter
 * - Direkte Kollisions-Markierung im Spaltenkopf & an betroffenen Zellen
 * - Barrierefreie Legende fuer alle 5 Fehlzeit-Typen inkl. Lohn-Wertung (U, K, K0, ÜA, SF)
 */
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  Calendar,
  ChevronLeft,
  ChevronRight,
  Clock,
  Filter,
  Users,
} from 'lucide-react';
import { ErrorBanner, ResizableMaximizeCanvas, Spinner } from '../common';
import { getErrorMessage, getErrorStatus } from '../../services';
import {
  getAbwesenheitsMatrix,
  type AbwesenheitsMatrixDaten,
  type MatrixEintrag,
  type MatrixKollision,
} from '../../services/urlaubskontoService';
import { formatDate } from '../../utils';
import { FEHLZEIT_LEGENDE, fehlzeitStyleFuer } from '../../utils/fehlzeiten';
import { ListenPagingLeiste, ListenSuche } from './ListenPagingLeiste';
import { MatrixTagesKopf } from './MatrixTagesKopf';
import { MatrixZeilenKopf } from './MatrixZeilenKopf';
import {
  SPANNEN,
  computeRange,
  parseIso,
  stepAnchor,
  toIso,
  type MatrixSpanne,
} from './matrixZeitachse';

interface Props {
  initialSpanne?: MatrixSpanne;
  /** ISO-Datum, in dessen Woche/Monat die Matrix startet (Default: heute). */
  initialAnchor?: string;
  compactTitle?: boolean;
  /** Von der Seite hochgezählt, nachdem ein Schreibvorgang den Resturlaub oder die Betriebsferien geändert hat. */
  reloadKey?: number;
}

export const AbwesenheitsMatrix: React.FC<Props> = ({
  initialSpanne = '2w',
  initialAnchor,
  compactTitle = false,
  reloadKey = 0,
}) => {
  const [spanne, setSpanne] = useState<MatrixSpanne>(initialSpanne);
  const [anchor, setAnchor] = useState<Date>(() => (initialAnchor ? parseIso(initialAnchor) : new Date()));
  const [kolonneId, setKolonneId] = useState<string>('');
  const [suche, setSuche] = useState<string>('');
  const [sucheAktiv, setSucheAktiv] = useState<string>('');
  const [page, setPage] = useState<number>(0);
  const [pageSize, setPageSize] = useState<number>(20);
  const [daten, setDaten] = useState<AbwesenheitsMatrixDaten | null>(null);
  const [laden, setLaden] = useState(true);
  const [fehler, setFehler] = useState('');
  // Nummer der laufenden Anfrage: eine verspätete Antwort (auch ihre 403) gehört
  // zu einem nicht mehr angezeigten Zeitraum oder Filter und wird verworfen
  const folge = useRef(0);

  useEffect(() => {
    const t = window.setTimeout(() => {
      const next = suche.trim();
      setSucheAktiv((prev) => {
        if (prev !== next) setPage(0);
        return next;
      });
    }, 250);
    return () => window.clearTimeout(t);
  }, [suche]);

  const range = useMemo(() => computeRange(anchor, spanne), [anchor, spanne]);
  const heuteIso = useMemo(() => toIso(new Date()), []);

  const fetchMatrix = useCallback(async () => {
    const nr = ++folge.current;
    const istAktuell = () => nr === folge.current;
    setLaden(true);
    setFehler('');
    try {
      const res = await getAbwesenheitsMatrix({
        von: range.von,
        bis: range.bis,
        kolonne_id: kolonneId || undefined,
        q: sucheAktiv || undefined,
        limit: pageSize,
        offset: page * pageSize,
      });
      if (istAktuell()) setDaten(res);
    } catch (e) {
      if (!istAktuell()) return;
      if (kolonneId && getErrorStatus(e) === 403) {
        // Die eigene Kolonne gehoert nur im Zeitraum ihrer Mitgliedschaft zu einem.
        // Wo sie wegfaellt, ist der Filter nicht mehr waehlbar: zurueck auf alle.
        setKolonneId('');
        setPage(0);
        return;
      }
      setFehler(getErrorMessage(e));
    } finally {
      // eine ueberholte Anfrage darf das Laden der juengsten nicht beenden
      if (istAktuell()) setLaden(false);
    }
  }, [range.von, range.bis, kolonneId, sucheAktiv, pageSize, page]);

  useEffect(() => {
    void fetchMatrix();
  }, [fetchMatrix, reloadKey]);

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
  const totalZeilen = daten?.total_zeilen ?? daten?.zeilen.length ?? 0;

  const matrixInhalt = (
    <section
      aria-labelledby="abwesenheits-matrix-heading"
      className={
        compactTitle
          ? 'min-w-0 max-w-full overflow-hidden rounded-lg border border-ink-border bg-surface shadow-[0_1px_2px_rgba(0,0,0,0.05)]'
          : 'flex min-h-0 min-w-0 max-w-full flex-col overflow-hidden rounded-lg border border-ink-border bg-surface shadow-[0_1px_2px_rgba(0,0,0,0.05)] lg:h-full'
      }
    >
      {/* Kopfleiste */}
      <div className="shrink-0 border-b border-ink-border bg-surface-sunken/60 px-4 py-3.5 sm:px-5">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <Calendar className="h-5 w-5 shrink-0 text-primary-ink" aria-hidden="true" />
              <h2
                id="abwesenheits-matrix-heading"
                className={compactTitle ? 'text-lg font-semibold text-ink' : 'text-xl font-semibold text-ink'}
              >
                Mitarbeiter-Zeitachsen-Matrix (Urlaub &amp; Fehlzeiten)
              </h2>
              {kollisionenGesamt > 0 && (
                <span className="inline-flex items-center gap-1 rounded border border-danger-600/30 bg-danger-50 px-2 py-0.5 text-xs font-semibold text-danger-600">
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
                      ? 'min-h-[38px] bg-primary-600 px-2.5 py-1.5 text-xs font-semibold text-primary-contrast transition-colors duration-150'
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

        {/* Zweite Zeile: Zeitraum-Label + Suche + Kolonnenfilter */}
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
          <span className="font-semibold text-ink tabular-nums">
            Zeitraum: {range.label}
          </span>
          <div className="flex flex-wrap items-center gap-2">
            <ListenSuche
              value={suche}
              onChange={setSuche}
              placeholder="Mitarbeiter / PNr. filtern…"
              ariaLabel="Matrix nach Mitarbeiter oder Personalnummer filtern"
              testId="matrix-suche"
            />
            {(daten?.kolonnen.length ?? 0) > 0 && (
              <label className="inline-flex items-center gap-1.5 text-ink-muted">
                <Filter className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Kolonne:</span>
                <select
                  aria-label="Kolonne filtern"
                  value={kolonneId}
                  onChange={(e) => {
                    setKolonneId(e.target.value);
                    setPage(0);
                  }}
                  className="min-h-[38px] rounded border border-ink-strong/60 bg-surface px-2 py-1 text-xs font-medium text-ink"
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
      </div>

      {/* Barrierefreie Legende aller 5 Fehlzeit-Typen + Lohn-Wertung */}
      <div className="shrink-0 border-b border-ink-border bg-surface-canvas/70 px-4 py-2.5 sm:px-5">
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
      <div className="flex min-h-0 flex-1 flex-col p-0">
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
          <>
          <div
            tabIndex={0}
            role="region"
            aria-label="Abwesenheitsmatrix"
            className="relative min-h-[200px] max-h-[55vh] flex-1 overflow-auto lg:max-h-none"
            data-testid="abwesenheits-matrix-scroll"
          >
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="bg-surface-sunken text-ink">
                  <th
                    scope="col"
                    className="sticky left-0 top-0 z-30 min-w-[164px] max-w-[210px] border-b border-r border-ink-border bg-surface-sunken px-3 py-2.5 text-xs font-semibold sm:min-w-[200px]"
                  >
                    Mitarbeiter / Kolonne
                  </th>
                  {daten.tage.map((tag) => (
                    <MatrixTagesKopf
                      key={tag}
                      tag={tag}
                      heuteIso={heuteIso}
                      feiertag={feiertagByTag.get(tag)}
                      ferien={istBetriebsferien(tag)}
                      kollisionen={kollisionByTag.get(tag) ?? []}
                    />
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-ink-border">
                {daten.zeilen.map((zeile) => (
                  <tr key={zeile.user_id} className="bg-surface hover:bg-surface-canvas/70">
                    <MatrixZeilenKopf
                      name={zeile.name}
                      kolonneName={zeile.kolonne_name}
                      urlaubRestTage={zeile.urlaub_rest_tage}
                    />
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
                              isHeute ? 'bg-primary-50/40' : '',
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
                        `${formatDate(eintrag.von_datum)} – ${formatDate(eintrag.bis_datum)}`,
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
                            zelleKollidiert ? 'bg-danger-50 ring-2 ring-inset ring-danger-600' : '',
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
          {totalZeilen > 0 && (
            <ListenPagingLeiste
              total={totalZeilen}
              page={page}
              pageSize={pageSize}
              onPageChange={setPage}
              onPageSizeChange={(sz) => {
                setPageSize(sz);
                setPage(0);
              }}
              unitLabel="Mitarbeiter"
              testIdPrefix="matrix-paging"
            />
          )}
          </>
        ) : null}

        {/* Direkte Kollisions-Zusammenfassung */}
        {daten && daten.kollisionen.length > 0 && (
          <div className="border-t border-ink-border bg-danger-50/70 px-4 py-3 sm:px-5">
            <div className="flex items-center gap-2 text-xs font-semibold text-danger-600">
              <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Erkannte Team- &amp; Vertreter-Kollisionen im sichtbaren Zeitraum</span>
            </div>
            <ul className="mt-2 grid grid-cols-1 gap-1.5 sm:grid-cols-2">
              {daten.kollisionen.slice(0, 8).map((k, idx) => (
                <li
                  key={`${k.datum}-${k.kolonne_name}-${idx}`}
                  className="flex items-center justify-between gap-2 rounded border border-danger-600/20 bg-surface px-2.5 py-1.5 text-xs"
                >
                  <span className="font-semibold text-ink tabular-nums">{formatDate(k.datum)}</span>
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

  if (compactTitle) return matrixInhalt;

  return (
    <ResizableMaximizeCanvas
      storageKey="abwesenheits-matrix"
      title="Mitarbeiter-Zeitachsen-Matrix"
      subtitle={daten ? `${totalZeilen} Mitarbeiter` : undefined}
      defaultHeight={560}
      bodyClassName="p-0 sm:p-0 lg:flex lg:flex-col"
    >
      {matrixInhalt}
    </ResizableMaximizeCanvas>
  );
};
