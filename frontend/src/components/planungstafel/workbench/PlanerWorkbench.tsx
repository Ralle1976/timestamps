/**
 * Planer-Workbench (Planer 2.0): Auftrags-Dock, Bedienleiste und
 * Ressourcen-Lanes in einem Verbund. Nichts wird vor "Bestätigen"
 * gespeichert; die Vorschau rechnet mit denselben Regeln wie der Server.
 */
import { useEffect, useMemo, useReducer, useState, type ReactNode } from 'react';
import type { DragEvent } from 'react';
import type { BoardFilter, BoardResponse, EinsatzOut, ErsatzKandidat } from '../../../services/planungstafelService';
import { getErrorMessage } from '../../../services';
import { LogikCheckBanner, ResizableMaximizeCanvas } from '../../common';
import { useCanvasLayout } from '../../common/resizableCanvasUtils';
import { auditPlanerBoard } from '../../../utils/logikAudit';
import type { Bundesland } from '../feiertage';
import AktionsLeiste, { type AktionsLeisteAktionen } from './AktionsLeiste';
import { feiertageKarte } from './auslastung';
import AuftragsDock from './AuftragsDock';
import ErsatzDialog from './ErsatzDialog';
import { MobilTagesPlan } from './MobilTagesPlan';
import { type Farbmodus, planIndex } from './farben';
import { dragTyp, einsatzDragLesen, MIME_AUFTRAG, MIME_EINSATZ } from './dragDaten';
import type { TafelBadge as BadgeWert } from './hinweise';
import { isoHeute, isoWochentag, tageZwischen, wochenImZeitraum, type Horizont } from './kalenderRaster';
import KonfliktBanner from './KonfliktBanner';
import { konfliktEinsaetze } from './ersatzKonflikte';
import RessourcenLanes from './RessourcenLanes';
import type { Muster } from './serienMuster';
import { blattZeilen, konfliktStand, spurenBauen, type Spur, type SpurFilter } from './spuren';
import TafelLegende from './TafelLegende';
import { KEINE_AUSWAHL, type TafelDaten, type VerschiebeZiel, type WorkbenchAktionen } from './tafelTypen';
import {
  LEER, MONTAG_BIS_FREITAG, bereichKlemmen, gewaehlteSpuren, verlaufReducer, type Aktion, type Zeitraum,
} from './zuweisung';
import {
  einsatzFinden, ersterFreierSlot, gespeicherteZellen, konfliktJeZelle, verschiebenVorschau, zuweisungVorschau,
  type Anfrage, type VorschauKonflikt, type ZellMark,
} from './zuweisungVorschau';

const KEINE_MARKS: Map<string, ZellMark> = new Map();
const KEINE_KONFLIKTE: VorschauKonflikt[] = [];

interface Props {
  board: BoardResponse;
  horizont: Horizont;
  farbmodus: Farbmodus;
  land: Bundesland;
  spurFilter: SpurFilter;
  filter?: BoardFilter;
  onFilterChange?(filter: BoardFilter): void;
  onSpurFilterChange?(spurFilter: SpurFilter): void;
  /** Sendet die Anfragen nacheinander; siehe usePlanerDaten.zuweisungSenden. */
  onZuweisen(anfragen: Anfrage[]): Promise<number>;
  onVerschieben(einsatz: EinsatzOut, ziel: VerschiebeZiel): Promise<void>;
  onEinsatzKlick(einsatz: EinsatzOut): void;
  /** Badges je Einsatz (Hinweise, Slice 2) — die Seite baut sie aus Board und Server-Hinweisen. */
  badges: Map<string, BadgeWert[]>;
  /** Ersatz-Assistent (Slice 2): Einsatz auf einen anderen Mitarbeiter umhängen. */
  onErsatzUebertragen(einsatz: EinsatzOut, kandidat: ErsatzKandidat): Promise<void>;
  onFehlzeiten(): void;
  onEinzelEinsatz(): void;
  onEinzelEinsatzFuerTag?(datum: string, spur: Spur): void;
  /** Meldung nach dem Speichern, z. B. Konflikte, die nur der Server sieht. */
  hinweis: string | null;
  onHinweisLoeschen(): void;
  /** Muster des Serien-Dialogs — es ersetzt einmal die Auswahl. */
  vorgabe: Muster | null;
  onVorgabeUebernommen(): void;
  mobilAnsicht?: 'tageskarten' | 'tafel';
  onMobilAnsichtChange?: (ansicht: 'tageskarten' | 'tafel') => void;
}

function WorkbenchSplitRow({ mobilAnsicht, children }: { mobilAnsicht: 'tageskarten' | 'tafel'; children: ReactNode }) {
  const { isInsideCanvas, isMaximized, customHeightPx } = useCanvasLayout();
  const stretchDesktop = isInsideCanvas && (isMaximized || customHeightPx !== null);
  return (
    <div
      className={
        mobilAnsicht === 'tageskarten'
          ? `hidden md:flex md:flex-row md:items-stretch md:gap-3 ${stretchDesktop ? 'md:min-h-0 md:flex-1' : ''}`
          : `flex flex-col gap-3 lg:flex-row lg:items-stretch ${stretchDesktop ? 'lg:min-h-0 lg:flex-1' : ''}`
      }
    >
      {children}
    </div>
  );
}

export default function PlanerWorkbench({
  board, horizont, farbmodus, land, spurFilter, filter, onFilterChange, onSpurFilterChange, badges,
  onZuweisen, onVerschieben, onEinsatzKlick, onErsatzUebertragen, onFehlzeiten, onEinzelEinsatz,
  onEinzelEinsatzFuerTag, hinweis, onHinweisLoeschen, vorgabe, onVorgabeUebernommen,
  mobilAnsicht: controlledMobilAnsicht, onMobilAnsichtChange,
}: Props) {
  const [verlauf, dispatch] = useReducer(verlaufReducer, LEER);
  const { state } = verlauf;
  const [speichert, setSpeichert] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);
  const [internalMobilAnsicht, setInternalMobilAnsicht] = useState<'tageskarten' | 'tafel'>('tageskarten');
  const mobilAnsicht = controlledMobilAnsicht ?? internalMobilAnsicht;
  const setMobilAnsicht = (next: 'tageskarten' | 'tafel') => {
    if (controlledMobilAnsicht === undefined) setInternalMobilAnsicht(next);
    onMobilAnsichtChange?.(next);
  };
  // Einsatz des offenen Ersatz-Assistenten; null = geschlossen.
  const [ersatz, setErsatz] = useState<EinsatzOut | null>(null);

  // Die Seite setzt die Vorgabe danach auf null — sonst liefe der Effekt bei jedem Render erneut.
  useEffect(() => {
    if (!vorgabe) return;
    if (hinweis) onHinweisLoeschen();
    setFehler(null);
    dispatch({
      typ: 'musterSetzen', auftragId: vorgabe.auftragId, zellen: vorgabe.zellen, bereich: vorgabe.bereich,
      slot: vorgabe.slot, notiz: vorgabe.notiz, zellNotizen: vorgabe.zellNotizen,
    });
    onVorgabeUebernommen();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [vorgabe]);

  const spuren = useMemo(() => spurenBauen(board, spurFilter), [board, spurFilter]);
  const alleSpuren = useMemo(() => spurenBauen(board, 'alle'), [board]);
  const logikFindings = useMemo(
    () =>
      auditPlanerBoard({
        board,
        filter: filter ?? {},
        spurFilter,
        sichtbareSpuren: spuren,
      }),
    [board, filter, spurFilter, spuren],
  );
  const handleLogikAction = (actionId: string) => {
    if (actionId === 'reset-filter') {
      onFilterChange?.({});
    } else if (actionId === 'reset-spur') {
      onSpurFilterChange?.('alle');
    } else if (actionId.startsWith('open-kolonne:')) {
      const kolonneId = actionId.slice('open-kolonne:'.length);
      onFilterChange?.({ kolonne_id: kolonneId });
      onSpurFilterChange?.('alle');
    } else if (actionId === 'open-all-kolonnen') {
      onFilterChange?.({});
      onSpurFilterChange?.('alle');
    }
  };
  const blatt = useMemo(() => blattZeilen(board), [board]);
  const dock = useMemo(() => board.auftrags_dock ?? [], [board]);
  const daten = useMemo<TafelDaten>(() => ({
    horizont, start: board.von, ende: board.bis,
    tage: tageZwischen(board.von, board.bis), wochen: wochenImZeitraum(board.von, board.bis),
    feiertage: board.feiertage ?? feiertageKarte(board.von, board.bis, land),
    farbmodus, heute: isoHeute(), mitKwSpalte: horizont === 'zweiwochen' || horizont === 'monat',
  }), [board, horizont, farbmodus, land]);
  const bestand = useMemo(() => konfliktStand(blatt), [blatt]);
  // Mitarbeiter-Einsätze mit hartem Konflikt (Slice 2) — das Banner führt zum Ersatz-Assistenten.
  const bannerKonflikte = useMemo(() => konfliktEinsaetze(blatt), [blatt]);
  // Legende: welche Aufträge bzw. Qualifikationen die sechs Farbtöne gerade meinen.
  const farbSchluessel = useMemo(() => {
    const namen = new Map<string, number>();
    for (const zeile of blatt) {
      const quellen: [string, string][] = farbmodus === 'qualifikation'
        ? (zeile.qualifikation_id && zeile.qualifikation_name ? [[zeile.qualifikation_id, zeile.qualifikation_name]] : [])
        : farbmodus === 'auftrag'
          ? zeile.einsaetze.map((e) => [e.auftrag_id ?? 'ohne', e.auftrag_name ?? 'Ohne Auftrag'])
          : [];
      for (const [id, name] of quellen) if (!namen.has(name)) namen.set(name, planIndex(id));
    }
    return [...namen].map(([name, index]) => ({ index, name }));
  }, [farbmodus, blatt]);

  const zuweisen = state.modus === 'zuweisen' ? state : null;
  const vorschau = useMemo(
    () => (zuweisen ? zuweisungVorschau(zuweisen, board, land) : null),
    [zuweisen, board, land],
  );
  const verschieben = useMemo(
    () => (state.modus === 'verschieben' ? verschiebenVorschau(state, board, land) : null),
    [state, board, land],
  );
  const konfliktListe = useMemo(
    () => vorschau?.konflikte ?? verschieben?.konflikte ?? KEINE_KONFLIKTE,
    [vorschau, verschieben],
  );
  const markierungen = useMemo(
    () => (konfliktListe.length ? konfliktJeZelle(konfliktListe) : KEINE_MARKS),
    [konfliktListe],
  );
  const auswahl = useMemo(
    () => (zuweisen && zuweisen.zellen.length ? new Set(zuweisen.zellen) : KEINE_AUSWAHL),
    [zuweisen],
  );
  const gewaehlt = useMemo(() => new Set(gewaehlteSpuren(state)), [state]);
  const geist = useMemo(() => (zuweisen ? {
    slot: zuweisen.slot,
    label: dock.find((a) => a.id === zuweisen.auftragId)?.name ?? 'Auftrag wählen',
  } : null), [zuweisen, dock]);
  // Ändert sich die Höhe über der Tafel (Bedienleiste, Konflikt-Banner), muss ihr Platz neu gemessen werden.
  const ausloeser = `${state.modus}|${konfliktListe.length > 0}|${Math.min(gewaehlt.size, 7)}|${hinweis ? 1 : 0}|${Math.min(bannerKonflikte.length, 9)}`;

  const sichtbar: Zeitraum = { von: daten.start, bis: daten.ende, wochentage: MONTAG_BIS_FREITAG };
  const envelope: Zeitraum = zuweisen
    ? { von: zuweisen.von, bis: zuweisen.bis, wochentage: zuweisen.wochentage }
    : sichtbar;

  async function bestaetigen() {
    if (state.modus === 'leer') return;
    setFehler(null);
    setSpeichert(true);
    try {
      if (state.modus === 'zuweisen') {
        await onZuweisen(vorschau?.anfragen ?? []);
      } else {
        await onVerschieben(
          state.einsatz, { spurId: state.zielSpurId, datum: state.zielDatum, slot: state.slot },
        );
      }
      dispatch({ typ: 'reset' });
    } catch (err) {
      setFehler(getErrorMessage(err));
      // Gespeicherte Zeiträume verlassen die Auswahl — der Rest bleibt zum erneuten Bestätigen.
      const erledigt = (err as { erledigt?: number }).erledigt ?? 0;
      if (erledigt > 0) {
        dispatch(state.modus === 'zuweisen'
          ? { typ: 'zellenWeg', zellen: gespeicherteZellen(vorschau?.anfragen ?? [], erledigt) }
          : { typ: 'reset' });
      }
    } finally {
      setSpeichert(false);
    }
  }

  // Jeder neue Anfang ruft die Meldung des vorigen Speicherns ab — sie gehört zum alten Stand.
  const starten = (a: Aktion) => {
    if (hinweis) onHinweisLoeschen();
    dispatch(a);
  };

  const tafelAktionen: WorkbenchAktionen = {
    malen: (spurId, von, bis, entfernen) => starten({
      typ: 'zellenMalen', spurId, von, bis, entfernen, slot: state.modus === 'leer' ? 'tag' : state.slot,
    }),
    spurToggle: (spur) => starten({ typ: 'spurToggle', spurId: spur.id, bereich: envelope }),
    einsatzKlick: onEinsatzKlick,
    ersatzOeffnen: setErsatz,
    einsatzDragStart: (einsatz, spurId, e) => {
      e.dataTransfer.setData(MIME_EINSATZ, JSON.stringify({
        id: einsatz.id, spurId, datum: einsatz.datum, slot: einsatz.slot,
      }));
      e.dataTransfer.effectAllowed = 'move';
    },
    drop: (ziel, e: DragEvent) => {
      const typ = dragTyp(e);
      if (typ === 'auftrag') {
        const aktueller = state.modus === 'leer' ? 'tag' : state.slot;
        const slot = ziel.aufChipSlot
          ?? (ziel.datum ? ersterFreierSlot(ziel.spur.zeile, ziel.datum, aktueller) : aktueller);
        starten({
          typ: 'auftragAblegen', auftragId: e.dataTransfer.getData(MIME_AUFTRAG), spurId: ziel.spur.id, slot,
          aufChip: ziel.aufChipSlot != null,
          bereich: ziel.datum
            ? { von: ziel.datum, bis: ziel.datum, wochentage: [isoWochentag(ziel.datum)] }
            : sichtbar,
        });
        return;
      }
      const drag = einsatzDragLesen(e);
      if (!drag) return;
      const einsatz = einsatzFinden(board, drag.id);
      const datum = ziel.datum ?? drag.datum;
      if (einsatz) {
        starten({
          typ: 'verschiebenStarten', einsatz, spurId: ziel.spur.id, datum,
          slot: ziel.aufChipSlot ?? ersterFreierSlot(ziel.spur.zeile, datum, drag.slot),
        });
      }
    },
  };

  const leistenAktionen: AktionsLeisteAktionen = {
    auftrag: (id) => starten(state.modus === 'zuweisen'
      ? { typ: 'auftragAendern', auftragId: id }
      : { typ: 'auftragWaehlen', auftragId: id, bereich: sichtbar }),
    spurRaus: (spurId) => {
      const spur = alleSpuren.find((s) => s.id === spurId);
      if (spur) dispatch({ typ: 'spurToggle', spurId, bereich: envelope });
    },
    bereich: (von, bis) => {
      // Außerhalb des Horizonts gibt es keine Zellen — die Raster enden an der Tafel.
      const bereich = bereichKlemmen({ von, bis, wochentage: envelope.wochentage }, daten.start, daten.ende);
      if (bereich) dispatch({ typ: 'bereichSetzen', von: bereich.von, bis: bereich.bis });
    },
    wochentag: (tag) => dispatch({ typ: 'wochentagToggle', tag }),
    slot: (s) => dispatch({ typ: 'slotSetzen', slot: s }),
    rueckgaengig: () => { dispatch({ typ: 'rueckgaengig' }); setFehler(null); onHinweisLoeschen(); },
    abbrechen: () => { dispatch({ typ: 'reset' }); setFehler(null); onHinweisLoeschen(); },
    bestaetigen: () => void bestaetigen(),
    einzelEinsatz: onEinzelEinsatz,
    notizLoeschen: () => dispatch({ typ: 'notizLoeschen' }),
  };

  return (
    <div className="space-y-3" data-testid="planer-workbench">
      {/* Smartphone-Umschalter (< 768 px): Tageskarten oder volle Tafel */}
      <div
        role="tablist"
        aria-label="Smartphone-Ansicht"
        className="flex items-center gap-1.5 rounded-xl border border-ink-border bg-surface p-1 md:hidden"
      >
        <button
          type="button"
          role="tab"
          aria-selected={mobilAnsicht === 'tageskarten'}
          data-testid="planer-mobile-ansicht-tageskarten"
          onClick={() => setMobilAnsicht('tageskarten')}
          className={`min-h-[44px] flex-1 rounded-lg px-3 py-2 text-xs font-semibold transition ${
            mobilAnsicht === 'tageskarten'
              ? 'bg-primary-600 text-primary-contrast'
              : 'text-ink hover:bg-surface-sunken'
          }`}
        >
          Tageskarten (Mobil)
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={mobilAnsicht === 'tafel'}
          data-testid="planer-mobile-ansicht-tafel"
          onClick={() => setMobilAnsicht('tafel')}
          className={`min-h-[44px] flex-1 rounded-lg px-3 py-2 text-xs font-semibold transition ${
            mobilAnsicht === 'tafel'
              ? 'bg-primary-600 text-primary-contrast'
              : 'text-ink hover:bg-surface-sunken'
          }`}
        >
          Volle Tafel (Quer)
        </button>
      </div>

      <ResizableMaximizeCanvas
        storageKey="planer-workbench"
        title="Planer 2.0 · Ressourcentafel"
        subtitle={`${daten.start} bis ${daten.ende} · ${spuren.length} Spuren`}
        isPrimary
        bodyClassName="flex flex-col gap-3"
      >
        <div className={mobilAnsicht === 'tageskarten' ? 'hidden md:block' : 'block'}>
          <AktionsLeiste
            state={state}
            spuren={alleSpuren}
            auftraege={dock}
            vorschau={vorschau}
            verschieben={verschieben}
            bestand={bestand}
            kannRueckgaengig={verlauf.frueher.length > 0}
            speichert={speichert}
            fehler={fehler}
            hinweis={hinweis}
            zeitraum={{ von: daten.start, bis: daten.ende }}
            aktionen={leistenAktionen}
          />
        </div>

        {/* Konflikt-Banner (Slice 2) gehört zur Tafel — die Tageskarten zeigen ihre Konflikte selbst. */}
        {bannerKonflikte.length > 0 && (
          <div className={mobilAnsicht === 'tageskarten' ? 'hidden md:block' : 'block'}>
            <KonfliktBanner konflikte={bannerKonflikte} onErsatz={setErsatz} />
          </div>
        )}

        <LogikCheckBanner findings={logikFindings} onAction={handleLogikAction} />

        {mobilAnsicht === 'tageskarten' && (
          <div className="md:hidden">
            <MobilTagesPlan
              tage={daten.tage}
              heute={daten.heute}
              spuren={spuren}
              onEinsatzKlick={(ein) => onEinsatzKlick(ein)}
              onNeuEinsatz={(datum, spur) => {
                if (onEinzelEinsatzFuerTag) {
                  onEinzelEinsatzFuerTag(datum, spur);
                } else {
                  onEinzelEinsatz();
                }
              }}
            />
          </div>
        )}

        <WorkbenchSplitRow mobilAnsicht={mobilAnsicht}>
          <AuftragsDock
            auftraege={dock}
            aktiverAuftragId={zuweisen?.auftragId ?? null}
            onZuweisen={(a) => starten({ typ: 'auftragWaehlen', auftragId: a.id, bereich: sichtbar })}
            ausloeser={ausloeser}
          />
          <div className="min-w-0 flex-1 flex flex-col">
            <RessourcenLanes
              spuren={spuren}
              daten={daten}
              blatt={blatt}
              auswahl={auswahl}
              gewaehlt={gewaehlt}
              vorschau={markierungen}
              geist={geist}
              badges={badges}
              aktionen={tafelAktionen}
              ausloeser={ausloeser}
            />
          </div>
        </WorkbenchSplitRow>
        <div className={mobilAnsicht === 'tageskarten' ? 'hidden md:block' : 'block'}>
          <TafelLegende
            farbmodus={farbmodus}
            mitFehlzeiten={spurFilter !== 'fahrzeug' && spurFilter !== 'maschine'}
            onFehlzeiten={onFehlzeiten}
            schluessel={farbSchluessel}
          />
        </div>
      </ResizableMaximizeCanvas>
      {ersatz && (
        <ErsatzDialog
          board={board}
          einsatz={ersatz}
          onUebertragen={onErsatzUebertragen}
          onClose={() => setErsatz(null)}
        />
      )}
    </div>
  );
}
