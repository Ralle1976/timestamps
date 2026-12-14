/**
 * PlanerPage (MS 10 Leitstand): Planungstafel mit freien Filtern,
 * gespeicherten Ansichten, Farbthemen/-modi, Zoomstufen und
 * Zeilenhoehe. Druck-Export laeuft ueber /planer/druck, der
 * DSGVO-Zweitmonitor ueber /planer/monitor (Monitor-Verwaltung hier).
 */
import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AlertTriangle, Boxes, CalendarClock, CalendarRange, Layers, Monitor, Printer } from 'lucide-react';
import { MainLayout } from '../layouts';
import { BereichsHistorieButton } from '../components/audit';
import { ErrorBanner, InfoTooltip } from '../components/common';
import { ArbeitsplanZuweisungPanel } from '../components/planung';
import {
  AuftragsPlanerGrid,
  AuslastungsMonitorPanel,
  BoardGrid,
  FilterBar,
  EinsatzDialog,
  MonitorVerwaltung,
  ZOOM_TAGE,
  type Farbmodus,
  type Thema,
  type Zeilenhoehe,
  type Zoom,
} from '../components/planungstafel';
import { useI18n } from '../i18n';
import type { DatumSlotZelle } from '../components/planungstafel/BoardGrid';
import { type DragInfo } from '../components/planungstafel/useDragSelect';
import { vorschauKonflikte, ersatzvorschlag } from '../components/planungstafel/konfliktPreview';
import { BUNDESLAENDER, BUNDESLAND_LABEL, type Bundesland } from '../components/planungstafel/feiertage';
import {
  getBoard, createEinsatz, updateEinsatz, stornoEinsatz,
  listAnsichten, createAnsicht, deleteAnsicht,
  type BoardFilter, type BoardResponse, type Ansicht, type EinsatzPayload,
} from '../services/planungstafelService';
import { getErrorMessage } from '../services';
import { FEHLZEIT_LEGENDE } from '../utils/fehlzeiten';

function isoHeute(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

function addTage(iso: string, n: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

const DEFAULTS = {
  zoom: 'woche' as Zoom, zeilenhoehe: 'komfort' as Zeilenhoehe,
  thema: 'hell' as Thema, modus: 'status' as Farbmodus,
};

export const PlanerPage: React.FC = () => {
  const navigate = useNavigate();
  const { t } = useI18n();
  const [ansichtModus, setAnsichtModus] = useState<
    'board' | 'auftraege' | 'auslastung' | 'arbeitsplaene'
  >('board');
  const [startDatum, setStartDatum] = useState(isoHeute);
  const [zoom, setZoom] = useState<Zoom>(DEFAULTS.zoom);
  const [zeilenhoehe, setZeilenhoehe] = useState<Zeilenhoehe>(DEFAULTS.zeilenhoehe);
  const [thema, setThema] = useState<Thema>(DEFAULTS.thema);
  const [modus, setModus] = useState<Farbmodus>(DEFAULTS.modus);
  const [filter, setFilter] = useState<BoardFilter>({});
  const [board, setBoard] = useState<BoardResponse | null>(null);
  const [ansichten, setAnsichten] = useState<Ansicht[]>([]);
  const [dialogZelle, setDialogZelle] = useState<DatumSlotZelle | null>(null);
  const [showMonitor, setShowMonitor] = useState(false);
  const [dialogRange, setDialogRange] = useState<{ von: string; bis: string; slot: string | null } | null>(null);
  const [dialogPrefill, setDialogPrefill] = useState<Partial<EinsatzPayload> | null>(null);
  const [dragInfo, setDragInfo] = useState<DragInfo | null>(null);
  const [land, setLand] = useState<Bundesland>('DE');
  const [error, setError] = useState('');

  const von = startDatum;
  const bis = addTage(startDatum, ZOOM_TAGE[zoom] - 1);

  const laden = useCallback(async () => {
    setError('');
    try {
      setBoard(await getBoard(von, bis, filter));
    } catch (err) {
      setError(getErrorMessage(err));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [von, bis, JSON.stringify(filter)]);

  useEffect(() => { void laden(); }, [laden]);

  const ansichtenLaden = useCallback(async () => {
    try {
      setAnsichten(await listAnsichten());
    } catch {
      // Ansichten sind optional — Board bleibt trotzdem nutzbar
    }
  }, []);

  useEffect(() => { void ansichtenLaden(); }, [ansichtenLaden]);

  async function einsatzSpeichern(id: string | null, payload: EinsatzPayload, tage?: string[]) {
    setError('');
    try {
      if (tage && tage.length > 1) {
        const res = await Promise.allSettled(tage.map((d) => createEinsatz({ ...payload, datum: d })));
        const fehler = res.filter((r) => r.status === 'rejected').length;
        await laden();
        if (fehler > 0) {
          const msg = `${fehler}/${tage.length} Tage konnten nicht geplant werden - Konflikt-Prüfung serverseitig (siehe Vorschau).`;
          setError(msg);
          throw new Error(msg);
        }
      } else if (tage && tage.length === 1) {
        await createEinsatz({ ...payload, datum: tage[0] });
        await laden();
      } else if (id) {
        await updateEinsatz(id, payload);
        await laden();
      } else {
        await createEinsatz(payload);
        await laden();
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : getErrorMessage(err);
      setError(msg);
      throw err;
    }
  }

  async function einsatzStorno(id: string) {
    setError('');
    try {
      await stornoEinsatz(id);
      await laden();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  }

  async function ansichtSpeichern(name: string) {
    setError('');
    try {
      await createAnsicht(name, { filter, zoom, thema, modus, zeilenhoehe, startDatum });
      await ansichtenLaden();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  }

  async function ansichtEntfernen(id: string) {
    setError('');
    try {
      await deleteAnsicht(id);
      await ansichtenLaden();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  }

  function ansichtUebernehmen(a: Ansicht) {
    const k = (a.konfig ?? {}) as Record<string, never>;
    if (k.filter !== undefined) setFilter(k.filter as unknown as BoardFilter);
    if (k.zoom) setZoom(k.zoom as unknown as Zoom);
    if (k.thema) setThema(k.thema as unknown as Thema);
    if (k.modus) setModus(k.modus as unknown as Farbmodus);
    if (k.zeilenhoehe) setZeilenhoehe(k.zeilenhoehe as unknown as Zeilenhoehe);
    if (k.startDatum) setStartDatum(k.startDatum as unknown as string);
  }


  async function dragCommit(info: DragInfo) {
    if (info.modus === 'move' && info.einsatz) {
      const e2 = info.einsatz;
      setError('');
      try {
        await updateEinsatz(e2.id, {
          mitarbeiter_id: info.zeileId,
          datum: info.bis,
          slot: (info.slot ?? e2.slot) as EinsatzPayload['slot'],
          status: e2.status,
          auftrag_id: e2.auftrag_id,
          kolonne_id: e2.kolonne_id,
          maschine_id: e2.maschine_id,
          start_zeit: e2.start_zeit,
          end_zeit: e2.end_zeit,
          notiz: e2.notiz,
        });
        await laden();
      } catch (err) {
        setError(getErrorMessage(err));
      }
      return;
    }
    // create/resize -> Serien-Dialog mit Range (resize startet hinter dem Block)
    const ziel = info.ziel;
    const von = info.modus === 'resize' ? addTage(info.von, 1) : info.von;
    setDialogZelle({ zeile: ziel.zeile, datum: von, slot: info.slot ?? 'tag', einsatz: null });
    setDialogRange({ von, bis: info.bis, slot: info.slot ?? 'tag' });
    setDialogPrefill(info.einsatz ? {
      auftrag_id: info.einsatz.auftrag_id,
      kolonne_id: info.einsatz.kolonne_id,
      maschine_id: info.einsatz.maschine_id,
      start_zeit: info.einsatz.start_zeit,
      end_zeit: info.einsatz.end_zeit,
      notiz: info.einsatz.notiz,
    } : null);
  }

  const gesamtKonflikte = board
    ? board.zeilen.reduce((acc, z) => acc + z.konflikte.length, 0)
    : 0;

  return (
    <MainLayout>
      <div className="space-y-5">
        {/* Handwerk-Cockpit Kopfleiste mit 3px Schichtkante */}
        <div className="zr-schichtkante-akzent flex flex-col gap-3 rounded-lg border border-ink-border bg-surface px-4 py-4 shadow-sm lg:flex-row lg:items-center lg:justify-between lg:px-5">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <CalendarClock className="h-5 w-5 text-primary-600" aria-hidden="true" />
              <h1 className="text-2xl font-semibold tracking-tight text-ink">
                Ressourcenplaner &amp; Planungstafel (SOLL)
              </h1>
              {gesamtKonflikte > 0 && (
                <span className="inline-flex items-center gap-1 rounded border border-danger-600/30 bg-danger-50 px-2 py-0.5 text-xs font-semibold tabular-nums text-danger-600">
                  <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                  {gesamtKonflikte} Konflikte
                </span>
              )}
            </div>
            <p className="mt-0.5 text-sm text-ink-muted">
              Einsatz-Vorausplanung mit Live-Konfliktprüfung gegen Urlaub, Krankheit und Doppelbelegungen.
              Zelle klicken oder waagerecht ziehen, um Einsätze zu planen.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div
              role="tablist"
              aria-label="Planer Ansicht"
              className="inline-flex overflow-hidden rounded-md border border-ink-strong bg-surface"
            >
              <button
                type="button"
                role="tab"
                aria-selected={ansichtModus === 'board'}
                data-testid="planer-mode-board"
                onClick={() => setAnsichtModus('board')}
                className={
                  ansichtModus === 'board'
                    ? 'min-h-[44px] bg-primary-600 px-3 py-1.5 text-xs font-semibold text-white'
                    : 'min-h-[44px] bg-surface px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-sunken'
                }
              >
                {t('arbeitsplaene.tabBoard')}
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={ansichtModus === 'auftraege'}
                data-testid="planer-mode-auftraege"
                onClick={() => setAnsichtModus('auftraege')}
                className={
                  ansichtModus === 'auftraege'
                    ? 'min-h-[44px] bg-primary-600 px-3 py-1.5 text-xs font-semibold text-white'
                    : 'min-h-[44px] bg-surface px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-sunken'
                }
              >
                Auftragsplaner
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={ansichtModus === 'auslastung'}
                data-testid="planer-mode-auslastung"
                onClick={() => setAnsichtModus('auslastung')}
                className={
                  ansichtModus === 'auslastung'
                    ? 'min-h-[44px] bg-primary-600 px-3 py-1.5 text-xs font-semibold text-white'
                    : 'min-h-[44px] bg-surface px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-sunken'
                }
              >
                Auslastungsmonitor
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={ansichtModus === 'arbeitsplaene'}
                data-testid="planer-mode-arbeitsplaene"
                onClick={() => setAnsichtModus('arbeitsplaene')}
                className={
                  ansichtModus === 'arbeitsplaene'
                    ? 'min-h-[44px] bg-primary-600 px-3 py-1.5 text-xs font-semibold text-white'
                    : 'min-h-[44px] bg-surface px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-sunken'
                }
              >
                {t('arbeitsplaene.tabPlans')}
              </button>
            </div>
            <InfoTooltip
              title="Planer-Ansichten (Woche, Monat, Grobplanung)"
              text="Wechseln Sie nahtlos zwischen Ressourcenplaner (mit Sculta-Ressourcen-Icons), Auftragsplaner (nach Baustelle/Auftrag gruppiert), Auslastungsmonitor (Soll/Ist-Feinjustierung für Mitarbeiter, Fahrzeuge & Maschinen) und Vorlagen/Arbeitsplänen. Alle Zeiträume lassen sich von Stunde/Woche bis Quartal (Grobplanung) umschalten."
              align="right"
            />
            <Link
              to="/urlaubskonto"
              className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-strong bg-surface-canvas px-3 py-1.5 text-xs font-semibold text-ink hover:bg-surface-sunken"
            >
              <CalendarRange className="h-3.5 w-3.5 text-primary-600" aria-hidden="true" />
              Urlaubs- &amp; Fehlzeiten-Matrix
            </Link>
            <button
              type="button"
              onClick={() => navigate('/planer/kapazitaet')}
              className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-sunken"
            >
              <Layers className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
              Kapazität &amp; Serien
            </button>
            <button
              type="button"
              onClick={() => navigate('/planer/ressourcen')}
              className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-sunken"
            >
              <Boxes className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
              Ressourcen
            </button>
            <MonitorVerwaltungToggle onToggle={() => setShowMonitor((s) => !s)} show={showMonitor} />
          </div>
        </div>

        {/* Sekundärzeile: Bundesland-Feiertage, Druck, Historie */}
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <BereichsHistorieButton bereich="planung" label="Änderungshistorie Planung" />
            <button
              type="button"
              onClick={() => navigate(`/planer/druck?von=${von}&bis=${bis}&zoom=${zoom}`)}
              className="inline-flex min-h-[44px] items-center gap-1.5 rounded border border-ink-strong bg-surface px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-sunken"
            >
              <Printer className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
              Druckansicht
            </button>
          </div>
          <label className="inline-flex items-center gap-1.5 text-ink-muted">
            <span className="font-medium">Feiertage:</span>
            <select
              id="land-sel"
              value={land}
              onChange={(e) => setLand(e.target.value as Bundesland)}
              className="min-h-[44px] rounded border border-ink-strong bg-surface px-2.5 py-1.5 text-xs font-medium text-ink"
            >
              {BUNDESLAENDER.map((b) => (
                <option key={b} value={b}>{BUNDESLAND_LABEL[b]}</option>
              ))}
            </select>
          </label>
        </div>

        {error && <ErrorBanner message={error} />}
        {showMonitor && <MonitorVerwaltung />}

        {ansichtModus === 'arbeitsplaene' ? (
          <ArbeitsplanZuweisungPanel
            vonDatum={von}
            bisDatum={bis}
            mitarbeiter={(board?.zeilen ?? []).map((z) => ({
              id: z.mitarbeiter_id,
              name: z.name,
            }))}
            auftraege={board?.optionen.auftraege ?? []}
            onChanged={() => void laden()}
          />
        ) : (
          <>

        {/* Klare barrierefreie Legende für Status & Fehlzeiten */}
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 rounded-lg border border-ink-border bg-surface px-4 py-2.5 text-xs">
          <span className="font-semibold text-ink">Legende:</span>
          <span className="inline-flex items-center gap-1.5">
            <span className="inline-block h-2.5 w-2.5 rounded-sm bg-primary-600" aria-hidden="true" />
            <span>Geplant</span>
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="inline-block h-2.5 w-2.5 rounded-sm bg-emerald-700" aria-hidden="true" />
            <span>Bestätigt</span>
          </span>
          <span className="h-3.5 w-px bg-ink-border" aria-hidden="true" />
          {FEHLZEIT_LEGENDE.map((item) => (
            <span key={item.gruppe} className="inline-flex items-center gap-1">
              <span
                className={`inline-flex min-w-[24px] items-center justify-center rounded border px-1 py-0.5 text-[10px] font-bold leading-none ${item.badgeClass}`}
              >
                {item.kuerzel}
              </span>
              <span className="text-ink-muted">{item.kurzLabel}</span>
            </span>
          ))}
        </div>

        {dragInfo && (
          <div className="rounded-lg border border-[#C2410C]/40 bg-[#FDF0E7] px-3.5 py-2.5 text-xs" aria-live="polite">
            <p className="font-semibold text-ink">
              Live-Vorschau ({dragInfo.modus === 'create' ? 'Neue Serie' : dragInfo.modus === 'move' ? 'Verschieben' : 'Verlängern'}
              {dragInfo.von !== dragInfo.bis ? `: ${dragInfo.von} – ${dragInfo.bis}` : `: ${dragInfo.von}`})
              — zum Bestätigen loslassen
            </p>
            {(() => {
              if (!board) return null;
              const zeile = board.zeilen.find((z) => z.mitarbeiter_id === dragInfo.zeileId);
              if (!zeile) return null;
              const ks = vorschauKonflikte(zeile, board.zeilen, dragInfo.von, dragInfo.bis,
                dragInfo.slot ?? 'tag', null, land);
              if (ks.length === 0) return <p className="mt-1 font-medium text-success-600">Keine Konflikte erkannt</p>;
              return (
                <ul className="mt-1 space-y-1">
                  {ks.map((k, i) => (
                    <li key={i} className={k.hart ? 'font-medium text-[#B91C1C]' : 'font-medium text-warning-600'}>
                      {k.hart ? 'Blockiert' : 'Hinweis'} · {k.regel}: {k.text}
                      {k.hart && (
                        <button type="button" onClick={() => {
                          const ersatz = ersatzvorschlag(zeile, board.zeilen, dragInfo.von, dragInfo.bis,
                            dragInfo.slot ?? 'tag', null, land);
                          if (ersatz) {
                            setDialogZelle({ zeile, datum: ersatz.von, slot: dragInfo.slot ?? 'tag', einsatz: null });
                            setDialogRange({ von: ersatz.von, bis: ersatz.bis, slot: dragInfo.slot ?? 'tag' });
                          }
                        }} className="ml-2 rounded border border-[#C2410C] bg-surface px-2 py-0.5 text-[11px] font-semibold text-[#C2410C]">
                          Ersatzvorschlag übernehmen
                        </button>
                      )}
                    </li>
                  ))}
                </ul>
              );
            })()}
          </div>
        )}

        {board && (
          <FilterBar
            startDatum={startDatum}
            onStartDatum={(v) => setStartDatum(v || isoHeute())}
            zoom={zoom}
            onZoom={setZoom}
            zeilenhoehe={zeilenhoehe}
            onZeilenhoehe={setZeilenhoehe}
            thema={thema}
            onThema={setThema}
            modus={modus}
            onModus={setModus}
            filter={filter}
            onFilter={setFilter}
            optionen={board.optionen}
            ansichten={ansichten}
            onAnsichtSpeichern={ansichtSpeichern}
            onAnsichtLaden={ansichtUebernehmen}
            onAnsichtLoeschen={ansichtEntfernen}
            onDrucken={() => navigate(`/planer/druck?von=${von}&bis=${bis}&zoom=${zoom}`)}
          />
        )}

        {board && ansichtModus === 'board' && (
          <BoardGrid
            board={board}
            startDatum={startDatum}
            zoom={zoom}
            zeilenhoehe={zeilenhoehe}
            thema={thema}
            modus={modus}
            land={land}
            onZellClick={(z) => { setDialogZelle(z); setDialogRange(null); }}
            onDragLive={setDragInfo}
            onDragCommit={dragCommit}
          />
        )}

        {board && ansichtModus === 'auftraege' && (
          <AuftragsPlanerGrid
            board={board}
            startDatum={startDatum}
            zoom={zoom}
            thema={thema}
            onZellClick={(z) => { setDialogZelle(z); setDialogRange(null); }}
          />
        )}

        {board && ansichtModus === 'auslastung' && (
          <AuslastungsMonitorPanel
            board={board}
            startDatum={startDatum}
            zoom={zoom}
          />
        )}

        <EinsatzDialog
          zelle={dialogZelle}
          optionen={board?.optionen ?? { abteilungen: [], kolonnen: [], auftraege: [], maschinen: [], qualifikationen: [] }}
          alleZeilen={board?.zeilen ?? null}
          land={land}
          range={dialogRange}
          prefill={dialogPrefill}
          onSpeichern={einsatzSpeichern}
          onStorno={einsatzStorno}
          onClose={() => { setDialogZelle(null); setDialogRange(null); setDialogPrefill(null); }}
        />
          </>
        )}
      </div>
    </MainLayout>
  );
}

function MonitorVerwaltungToggle({ onToggle, show }: { onToggle: () => void; show: boolean }) {
  return (
    <button
      type="button"
      onClick={onToggle}
      className="inline-flex min-h-[44px] items-center gap-1.5 rounded-md border border-ink-strong bg-surface px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface-sunken"
    >
      <Monitor className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
      {show ? 'Monitor ausblenden' : 'Zweitmonitor'}
    </button>
  );
}
