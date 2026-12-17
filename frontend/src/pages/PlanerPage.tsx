/**
 * PlanerPage (Planer 2.0): All-in-One-Disposition. Die Tafel plant Aufträge
 * auf Mitarbeiter, Kolonnen, Fahrzeuge und Maschinen in Woche, 2 Wochen,
 * Monat oder Quartal; Auftragsplaner, Auslastungsmonitor und Arbeitspläne bleiben als Tabs.
 * Druck-Export läuft über /planer/druck, der DSGVO-Zweitmonitor über /planer/monitor.
 */
import React, { useEffect, useMemo, useState } from 'react';
import { MainLayout } from '../layouts';
import { ErrorBanner, LogikCheckBanner } from '../components/common';
import { useAuth } from '../hooks';
import { hatAktivenBoardFilter } from '../utils/logikAudit';
import { ScenarioPickerLauncher } from '../components/hilfe';
import { ArbeitsplanZuweisungPanel } from '../components/planung';
import {
  AnsichtFilterPanel, AuftragsPlanerGrid, AuslastungsMonitorPanel, EinsatzDialog, FehlzeitenDrawer,
  FilterKnopf, MonitorVerwaltung, PlanerMobileZoomFrame, PlanerWorkbench, Schnellaktionen, SerienDialog, SpurFilter, Werkzeugleiste,
  WochenKlonenDialog, usePlanerDaten,
} from '../components/planungstafel';
import type { AnsichtModus } from '../components/planungstafel/AnsichtTabs';
import { filterAusAnsicht } from '../components/planungstafel/ansichtFilter';
import type { DialogZelle } from '../components/planungstafel/EinsatzDialog';
import type { Bundesland } from '../components/planungstafel/feiertage';
import { FARBMODI, type Farbmodus } from '../components/planungstafel/workbench/farben';
import { badgesBauen, KEINE_BADGE_KARTE } from '../components/planungstafel/workbench/hinweise';
import { horizontEnde, horizontStart, isoHeute, type Horizont } from '../components/planungstafel/workbench/kalenderRaster';
import type { Sprung } from '../components/planungstafel/workbench/leitfaden';
import type { Muster } from '../components/planungstafel/workbench/serienMuster';
import { MobilePlanerHinweis } from '../components/planungstafel/workbench/MobilePlanerHinweis';
import {
  istMobileHinweisUnterdrueckt,
  speichereMobileHinweisUnterdrueckt,
} from '../components/planungstafel/workbench/mobilPlanerHelpers';
import {
  SPUR_FILTER, blattZeilen, konfliktStand, type SpurFilter as SpurFilterWert,
} from '../components/planungstafel/workbench/spuren';
import type { Ansicht, BoardFilter, EinsatzOut, HauptRessourceTyp } from '../services/planungstafelService';

const STAND_KEY = 'timestamps.planer.stand';
const ISO_TAG = /^\d{4}-\d{2}-\d{2}$/;
/** Alte Zoomstufen gespeicherter Ansichten, übersetzt in die Horizonte der Tafel. */
const ZOOM_ZU_HORIZONT: Record<string, Horizont> = {
  stunde: 'woche', tag: 'woche', woche: 'woche', zweiwochen: 'zweiwochen',
  vierwochen: 'monat', monat: 'monat', quartal: 'quartal',
};

interface Stand {
  horizont: Horizont;
  /** Bezugstag — die Tafel beginnt am Horizont-Anfang dieses Tags. */
  anker: string;
  filter: BoardFilter;
  spurFilter: SpurFilterWert;
  farbmodus: Farbmodus;
}

const START: Stand = {
  horizont: 'woche', anker: isoHeute(), filter: {}, spurFilter: 'alle', farbmodus: 'status',
};

/** Nimmt nur bekannte Werte — eine veraltete oder kaputte Ansicht darf die Seite nicht lahmlegen. */
function ausKonfig(k: Record<string, unknown> | null): Partial<Stand> {
  if (!k) return {};
  const horizont = typeof k.zoom === 'string' ? ZOOM_ZU_HORIZONT[k.zoom] : undefined;
  const spurFilter = SPUR_FILTER.find((f) => f.id === k.spurFilter)?.id;
  const farbmodus = FARBMODI.find((f) => f.id === k.modus)?.id;
  const filter = filterAusAnsicht(k);
  return {
    ...(horizont && { horizont }),
    ...(spurFilter && { spurFilter }),
    ...(farbmodus && { farbmodus }),
    ...(typeof k.startDatum === 'string' && ISO_TAG.test(k.startDatum) && { anker: k.startDatum }),
    ...(filter && { filter }),
  };
}

function leseStand(): Partial<Stand> {
  try {
    const raw = localStorage.getItem(STAND_KEY);
    return raw ? ausKonfig(JSON.parse(raw) as Record<string, unknown>) : {};
  } catch {
    // Gesperrter Speicher oder kaputter Inhalt — es gelten die Vorgaben
    return {};
  }
}

export const PlanerPage: React.FC = () => {
  const { isAdmin } = useAuth();
  const [ansichtModus, setAnsichtModus] = useState<AnsichtModus>('board');
  const [stand, setStand] = useState<Stand>({ ...START, ...leseStand() });
  const [filterOffen, setFilterOffen] = useState(false);
  const [mobilHinweisOffen, setMobilHinweisOffen] = useState(() => !istMobileHinweisUnterdrueckt());
  const [mobilAnsicht, setMobilAnsicht] = useState<'tageskarten' | 'tafel'>('tageskarten');
  const [kompaktFokus, setKompaktFokus] = useState(false);
  const [fehlzeiten, setFehlzeiten] = useState(false);
  const [showMonitor, setShowMonitor] = useState(false);
  const [land, setLand] = useState<Bundesland>('DE');
  const [dialog, setDialog] = useState<DialogZelle | null>(null);
  const [serienDialog, setSerienDialog] = useState<'serie' | 'phase' | null>(null);
  const [klonOffen, setKlonOffen] = useState(false);
  const [vorgabe, setVorgabe] = useState<Muster | null>(null);

  const von = horizontStart(stand.horizont, stand.anker);
  const bis = horizontEnde(stand.horizont, von);
  const filterSchluessel = JSON.stringify(stand.filter);
  const daten = usePlanerDaten(von, bis, filterSchluessel);
  const board = daten.board;

  useEffect(() => {
    try {
      localStorage.setItem(STAND_KEY, JSON.stringify({
        zoom: stand.horizont, modus: stand.farbmodus, spurFilter: stand.spurFilter,
      }));
    } catch {
      // Speicher gesperrt — die Einstellung gilt nur für diese Sitzung
    }
  }, [stand.horizont, stand.farbmodus, stand.spurFilter]);

  const set = (teil: Partial<Stand>) => setStand((s) => ({ ...s, ...teil }));
  const konflikte = useMemo(
    () => (board ? konfliktStand(blattZeilen(board)) : { hart: 0, weich: 0 }),
    [board],
  );
  // Entwürfe sind Einsätze mit Status „geplant“ — Zähler und Sammel-Bestätigung meinen denselben Bestand.
  const entwuerfe = useMemo(
    () => (board ? blattZeilen(board).flatMap((z) => z.einsaetze).filter((e) => e.status === 'geplant') : []),
    [board],
  );
  // Badges je Einsatz (Hinweise, Slice 2) — eine Karte für die ganze Tafel.
  const badges = useMemo(
    () => (board ? badgesBauen(board, daten.hinweise) : KEINE_BADGE_KARTE),
    [board, daten.hinweise],
  );
  const effectiveKompaktFokus = ansichtModus === 'board' && kompaktFokus;
  const dialogTyp: HauptRessourceTyp = stand.spurFilter === 'fahrzeug' || stand.spurFilter === 'maschine'
    ? stand.spurFilter
    : 'mitarbeiter';

  const springen = (s: Sprung) => {
    if (s.typ === 'horizont') set({ horizont: s.horizont });
    else if (s.typ === 'ansicht') setAnsichtModus(s.ansicht);
    else if (s.typ === 'serie') setSerienDialog('serie');
    else if (s.typ === 'phase') setSerienDialog('phase');
    else if (s.typ === 'wocheKopieren') setKlonOffen(true);
    else setFehlzeiten(true);
  };
  // Die Tafel übernimmt das Muster oben — die Aktionsleiste mit Konfliktprüfung muss ins Bild.
  const vorgabeUebernommen = () => {
    setVorgabe(null);
    document.querySelector('[data-testid="planer-aktionsleiste"]')?.scrollIntoView({ block: 'start' });
  };

  const einsatzKlick = (einsatz: EinsatzOut) => {
    const zeile = board && blattZeilen(board).find((z) => z.einsaetze.some((e) => e.id === einsatz.id));
    if (zeile) setDialog({ zeile, datum: einsatz.datum, slot: einsatz.slot, einsatz });
  };

  let inhalt: React.ReactNode = null;
  if (board) {
    if (ansichtModus === 'board') {
      inhalt = (
        <PlanerWorkbench
          // Neuer Zeitraum oder Filter = andere Tafel; eine angefangene Auswahl gehört zur alten.
          key={`${von}|${bis}|${stand.spurFilter}|${filterSchluessel}`}
          board={board}
          horizont={stand.horizont}
          farbmodus={stand.farbmodus}
          land={land}
          spurFilter={stand.spurFilter}
          filter={stand.filter}
          onFilterChange={(filter) => set({ filter })}
          onSpurFilterChange={(spurFilter) => set({ spurFilter })}
          hinweis={daten.hinweis || null}
          onHinweisLoeschen={daten.hinweisLoeschen}
          onZuweisen={daten.zuweisungSenden}
          onVerschieben={daten.einsatzVerschieben}
          onEinsatzKlick={einsatzKlick}
          badges={badges}
          onErsatzUebertragen={daten.einsatzUmhaengen}
          onFehlzeiten={() => setFehlzeiten(true)}
          onEinzelEinsatz={() => setDialog({ zeile: null, datum: von, slot: null, einsatz: null })}
          onEinzelEinsatzFuerTag={(datum, spur) =>
            setDialog({ zeile: spur.zeile ?? null, datum, slot: null, einsatz: null })
          }
          vorgabe={vorgabe}
          onVorgabeUebernommen={vorgabeUebernommen}
          mobilAnsicht={mobilAnsicht}
          onMobilAnsichtChange={setMobilAnsicht}
        />
      );
    } else if (ansichtModus === 'auftraege') {
      const einsaetzeVorhanden = [...board.zeilen, ...board.ressourcen_zeilen].some((z) =>
        z.einsaetze.some((e) => e.status !== 'abgesagt'),
      );
      const auftragFilterLeer =
        !einsaetzeVorhanden && board.optionen.auftraege.length === 0 && hatAktivenBoardFilter(stand.filter);
      inhalt = (
        <div className="space-y-3">
          {auftragFilterLeer && (
            <LogikCheckBanner
              findings={[
                {
                  id: 'auftragsplaner-zero-matches',
                  bereich: 'planer',
                  severity: 'warning',
                  titel: '0 Treffer im Auftragsplaner durch aktive Filter',
                  warum:
                    'Die aktiven Board-Filter blenden alle Ressourcen und Aufträge im gewählten Zeitraum aus.',
                  naechsterSchritt: 'Filter zurücksetzen, um wieder alle Aufträge zu sehen.',
                  wizardSlug: 'planer-auftragsplaner',
                  actions: [{ id: 'reset-filter', label: 'Filter zurücksetzen', variant: 'primary' }],
                },
              ]}
              onAction={(id) => {
                if (id === 'reset-filter') set({ filter: {} });
              }}
            />
          )}
          <AuftragsPlanerGrid
            board={board}
            startDatum={von}
            zoom={stand.horizont}
            thema="hell"
            onZellClick={setDialog}
            badges={badges}
          />
        </div>
      );
    } else if (ansichtModus === 'auslastung') {
      inhalt = <AuslastungsMonitorPanel board={board} startDatum={von} zoom={stand.horizont} />;
    } else {
      inhalt = (
        <ArbeitsplanZuweisungPanel
          vonDatum={von}
          bisDatum={bis}
          mitarbeiter={board.zeilen.map((z) => ({ id: z.mitarbeiter_id ?? z.zeile_id, name: z.name }))}
          auftraege={board.optionen.auftraege}
          onChanged={() => void daten.laden()}
        />
      );
    }
  }

  return (
    <MainLayout>
      <div className="flex flex-col gap-4">
        {!effectiveKompaktFokus && (
          <MobilePlanerHinweis
            offen={mobilHinweisOffen}
            onBestaetigen={(dauerhaft) => {
              speichereMobileHinweisUnterdrueckt(dauerhaft);
              setMobilHinweisOffen(false);
            }}
          />
        )}
        <div className={effectiveKompaktFokus ? 'hidden md:block' : undefined}>
          <Werkzeugleiste
            ansicht={ansichtModus}
            onAnsicht={setAnsichtModus}
            horizont={stand.horizont}
            onHorizont={(horizont) => set({ horizont })}
            start={von}
            ende={bis}
            onAnker={(anker) => set({ anker })}
            konflikte={konflikte}
            onFehlzeiten={() => setFehlzeiten(true)}
            mitFehlzeiten={ansichtModus !== 'board' || (stand.spurFilter !== 'fahrzeug' && stand.spurFilter !== 'maschine')}
            monitorOffen={showMonitor}
            onMonitor={() => setShowMonitor(!showMonitor)}
          >
            {ansichtModus === 'board' && (
              <SpurFilter filter={stand.spurFilter} onFilter={(spurFilter) => set({ spurFilter })} />
            )}
            <FilterKnopf filter={stand.filter} offen={filterOffen} onToggle={() => setFilterOffen(!filterOffen)} />
            <ScenarioPickerLauncher variant="compact" initialCategory="planer" buttonLabel="Assistent" />
          </Werkzeugleiste>
        </div>

        {board && (
          <div className={`order-3 md:order-2 ${effectiveKompaktFokus ? 'hidden md:block' : ''}`}>
            <Schnellaktionen
              entwuerfe={entwuerfe.length}
              onSerie={() => setSerienDialog('serie')}
              onPhase={() => setSerienDialog('phase')}
              onBestaetigen={() => daten.entwuerfeBestaetigen(entwuerfe.map((e) => e.id))}
              onWocheKopieren={() => setKlonOffen(true)}
              onSprung={springen}
            />
          </div>
        )}

        {filterOffen && board && (
          <div className={effectiveKompaktFokus ? 'hidden md:block' : undefined}>
            <AnsichtFilterPanel
              optionen={board.optionen}
              filter={stand.filter}
              onFilter={(filter) => set({ filter })}
              farbmodus={stand.farbmodus}
              onFarbmodus={(farbmodus) => set({ farbmodus })}
              land={land}
              onLand={setLand}
              ansichten={daten.ansichten}
              onLaden={(a: Ansicht) => setStand((s) => ({ ...s, ...ausKonfig(a.konfig) }))}
              onSpeichern={(name) => daten.ansichtSpeichern(name, {
                filter: stand.filter, zoom: stand.horizont, modus: stand.farbmodus,
                spurFilter: stand.spurFilter, startDatum: stand.anker,
              })}
              onLoeschen={daten.ansichtLoeschen}
            />
          </div>
        )}

        <div className="order-2 space-y-4 md:order-3">
          {daten.error && <ErrorBanner message={daten.error} onRetry={() => void daten.laden()} retryLabel="Erneut laden" />}
          {showMonitor && isAdmin && <MonitorVerwaltung />}
          {ansichtModus === 'board' ? (
            <PlanerMobileZoomFrame
              compactFocus={kompaktFokus}
              onCompactFocusChange={setKompaktFokus}
            >
              {inhalt}
            </PlanerMobileZoomFrame>
          ) : (
            inhalt
          )}
        </div>

        <FehlzeitenDrawer
          offen={fehlzeiten}
          onClose={() => setFehlzeiten(false)}
          horizont={stand.horizont}
          start={von}
        />
        {board && serienDialog && (
          <SerienDialog
            variante={serienDialog}
            board={board}
            zeitraum={{ von, bis }}
            onHorizont={(horizont, anker) => { setAnsichtModus('board'); set({ horizont, anker }); }}
            onUebernehmen={(muster) => { setSerienDialog(null); setAnsichtModus('board'); setVorgabe(muster); }}
            onClose={() => setSerienDialog(null)}
          />
        )}
        {board && klonOffen && (
          <WochenKlonenDialog
            von={von}
            onKopiert={() => void daten.laden()}
            onClose={() => setKlonOffen(false)}
          />
        )}
        <EinsatzDialog
          zelle={dialog}
          optionen={board?.optionen ?? { abteilungen: [], kolonnen: [], auftraege: [], maschinen: [], qualifikationen: [] }}
          alleZeilen={board?.zeilen ?? null}
          ressourcenZeilen={board?.ressourcen_zeilen ?? null}
          defaultTyp={dialogTyp}
          land={land}
          range={null}
          onRessourceAnlegen={daten.ressourceAnlegen}
          onSpeichern={daten.einsatzSpeichern}
          onStorno={daten.einsatzStorno}
          onClose={() => setDialog(null)}
        />
      </div>
    </MainLayout>
  );
};
