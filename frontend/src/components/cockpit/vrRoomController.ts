/**
 * Zustand des VR-Leitstands (S-VR-Planer): Panel, Woche, Fokus, Zellauswahl und die
 * Einsatz-Mutationen. Rein logisch ohne three oder DOM. Die XR-Session endet nur über
 * vrVerlassen() und in2dOeffnen() — nie beim Umschalten der Panels oder beim Planen.
 */
import { getErrorMessage } from '../../services/api';
import {
  createEinsatz,
  getBoard,
  stornoEinsatz,
  updateEinsatz,
  type EinsatzOut,
  type ZeileOut,
} from '../../services/planungstafelService';
import type { CockpitKpi } from '../../types';
import type { ApiKeySummary } from '../../types/integration';
import { alleZeilen, fokusEintraege, inboxListe, wandZeilen } from './vrBoardAuswahl';
import { isoDatum, montagDerWoche, plusTage } from './vrKalender';
import { portalFuerPanel, type StationKey, type VrPanelId } from './vrPanels';
import { formularFuer, payloadFuer } from './vrEinsatzPayload';
import type { VrAuswahl, VrFormular, VrRoomStand } from './vrRoomTypen';
import {
  SLOT_REIHENFOLGE,
  ZEILEN_JE_WAND,
  type AktionsFeld,
  type AktionsZone,
  type Zelle,
} from './vrWallLayout';

export interface VrRoomDienste {
  getBoard: typeof getBoard;
  createEinsatz: typeof createEinsatz;
  updateEinsatz: typeof updateEinsatz;
  stornoEinsatz: typeof stornoEinsatz;
}

/** Formular-Schlüssel der vier Aktionsfelder. */
const FORMULAR_SCHLUESSEL = {
  auftrag: 'auftrag_id',
  kolonne: 'kolonne_id',
  maschine: 'maschine_id',
  slot: 'slot',
} as const satisfies Record<AktionsFeld, keyof VrFormular>;

export class VrRoomController {
  private zustand: VrRoomStand;
  private zuhoerer = new Set<(stand: VrRoomStand) => void>();
  private session: { end: () => Promise<void> } | null = null;
  /** Zählt die Board-Läufe, damit eine veraltete Antwort nicht die neuere Woche überschreibt. */
  private folge = 0;

  constructor(
    private readonly dienste: VrRoomDienste = { getBoard, createEinsatz, updateEinsatz, stornoEinsatz },
    heute: string = isoDatum(new Date()),
  ) {
    const von = montagDerWoche(heute);
    this.zustand = {
      activeVrPanel: 'planer',
      von,
      bis: plusTage(von, 6),
      nurKonflikte: false,
      zeilenSeite: 0,
      fokus: null,
      auswahl: null,
      formular: { auftrag_id: null, kolonne_id: null, maschine_id: null, slot: 'tag' },
      umlegen: null,
      stornoBestaetigt: false,
      busy: false,
      ladet: false,
      meldung: null,
      board: null,
      boardFehler: null,
      kpi: null,
      kpiFehler: null,
      apiKeys: [],
      apiKeysFehler: null,
    };
  }

  get stand(): VrRoomStand {
    return this.zustand;
  }

  subscribe(zuhoerer: (stand: VrRoomStand) => void): () => void {
    this.zuhoerer.add(zuhoerer);
    return () => {
      this.zuhoerer.delete(zuhoerer);
    };
  }

  private setzen(teil: Partial<VrRoomStand>): void {
    this.zustand = { ...this.zustand, ...teil };
    for (const zuhoerer of this.zuhoerer) zuhoerer(this.zustand);
  }

  /** Auswahl, Umlegen und Storno-Nachfrage gehören zur offen gezeigten Zelle. */
  private schliessen(teil: Partial<VrRoomStand> = {}): void {
    this.setzen({ auswahl: null, umlegen: null, stornoBestaetigt: false, meldung: null, ...teil });
  }

  private zeile(zeileId: string): ZeileOut | undefined {
    return alleZeilen(this.zustand.board).find((z) => z.zeile_id === zeileId);
  }

  // ---- Wege aus dem Raum: die einzigen Stellen, an denen die Session endet ----

  sessionSetzen(session: { end: () => Promise<void> } | null): void {
    this.session = session;
  }

  async vrVerlassen(): Promise<void> {
    await this.session?.end();
  }

  async in2dOeffnen(): Promise<string> {
    const route = portalFuerPanel(this.zustand.activeVrPanel).route;
    await this.vrVerlassen();
    return route;
  }

  // ---- Panels, Woche, Fokus ----

  panelOeffnen(id: VrPanelId): void {
    if (id === this.zustand.activeVrPanel) return;
    this.schliessen({ activeVrPanel: id, zeilenSeite: 0 });
  }

  /** Blättert um ganze Wochen; Auswahl und Zeilenseite gelten nur für die alte Woche. */
  async woche(delta: number): Promise<void> {
    // Solange eine Mutation läuft, landet die Auswahl ihrer Zelle sonst in der neuen Woche.
    if (this.zustand.busy) return;
    this.schliessen({
      von: plusTage(this.zustand.von, delta * 7),
      bis: plusTage(this.zustand.bis, delta * 7),
      zeilenSeite: 0,
    });
    await this.boardLaden();
  }

  async nurKonflikteUmschalten(): Promise<void> {
    if (this.zustand.busy) return;
    this.schliessen({ nurKonflikte: !this.zustand.nurKonflikte });
    await this.boardLaden();
  }

  zeilenSeite(delta: number): void {
    const anzahl = wandZeilen(this.zustand.fokus, this.zustand.board).length;
    const letzte = Math.max(0, Math.ceil(anzahl / ZEILEN_JE_WAND) - 1);
    this.schliessen({ zeilenSeite: Math.min(letzte, Math.max(0, this.zustand.zeilenSeite + delta)) });
  }

  /** Klick auf eine Station: Überblick, dann Eintrag für Eintrag, dann wieder frei. */
  stationWaehlen(station: StationKey): void {
    const aktuell = this.zustand.fokus;
    const index = aktuell?.station === station ? aktuell.index + 1 : -1;
    const fokus = index >= fokusEintraege(station, this.zustand.board).length ? null : { station, index };
    this.schliessen({ fokus, zeilenSeite: 0 });
  }

  fokusAufheben(): void {
    this.schliessen({ fokus: null, zeilenSeite: 0 });
  }

  /** Eintrag der Konflikt-Inbox: zeigt die Planungstafel und öffnet die Konfliktzelle. */
  inboxEintragWaehlen(index: number): void {
    const eintrag = inboxListe(this.zustand.board)[index];
    if (!eintrag || this.zustand.busy || this.zustand.umlegen) return;
    const position = alleZeilen(this.zustand.board).findIndex((z) => z.zeile_id === eintrag.zeile.zeile_id);
    const slot = SLOT_REIHENFOLGE.find((s) => s === eintrag.konflikt.slot) ?? 'tag';
    this.schliessen({
      activeVrPanel: 'planer',
      fokus: null,
      zeilenSeite: Math.max(0, Math.floor(position / ZEILEN_JE_WAND)),
    });
    this.zelleWaehlen({ zeileId: eintrag.zeile.zeile_id, datum: eintrag.konflikt.datum, slot });
  }

  setKpi(kpi: CockpitKpi | null, fehler: string | null = null): void {
    this.setzen({ kpi, kpiFehler: fehler });
  }

  setApiKeys(apiKeys: ApiKeySummary[], fehler: string | null = null): void {
    this.setzen({ apiKeys, apiKeysFehler: fehler });
  }

  // ---- Zellauswahl und Aktionspanel ----

  zelleWaehlen(zelle: Zelle): void {
    const s = this.zustand;
    if (s.busy) return;
    if (s.umlegen) {
      void this.umsetzen(s.umlegen, zelle);
      return;
    }
    const zeile = this.zeile(zelle.zeileId);
    const einsatz = zeile?.einsaetze.find((e) => e.datum === zelle.datum && e.slot === zelle.slot) ?? null;
    this.setzen({
      auswahl: { ...zelle, einsatzId: einsatz?.id ?? null },
      formular: formularFuer(einsatz, zeile, s.board, zelle.slot),
      stornoBestaetigt: false,
      meldung: null,
    });
  }

  optionSchritt(feld: AktionsFeld, schritt: 1 | -1): void {
    const { auswahl, busy, formular } = this.zustand;
    if (!auswahl || busy) return;
    const schluessel = FORMULAR_SCHLUESSEL[feld];
    const werte: readonly (string | null)[] = feld === 'slot' ? SLOT_REIHENFOLGE : this.werte(feld);
    const i = werte.indexOf(formular[schluessel] ?? null);
    this.setzen({ formular: { ...formular, [schluessel]: werte[(i + schritt + werte.length) % werte.length] } });
  }

  /** Werte eines Feldes mit „ohne" vorweg; Kolonne und Maschine nur am Mitarbeiter. */
  private werte(feld: Exclude<AktionsFeld, 'slot'>): (string | null)[] {
    const optionen = this.zustand.board?.optionen;
    if (feld === 'auftrag') return [null, ...(optionen?.auftraege.map((a) => a.id) ?? [])];
    if (this.zustand.auswahl && this.zeile(this.zustand.auswahl.zeileId)?.ressource_typ !== 'mitarbeiter') return [null];
    if (feld === 'kolonne') return [null, ...(optionen?.kolonnen.map((k) => k.id) ?? [])];
    return [null, ...(optionen?.maschinen.map((m) => m.id) ?? [])];
  }

  slotWaehlen(slot: VrAuswahl['slot']): void {
    const { auswahl, busy, formular } = this.zustand;
    if (!auswahl || busy) return;
    this.setzen({ formular: { ...formular, slot } });
  }

  /** Setzt ein Feld direkt (Auswahlmenü des 2D-Zwillings); null = „ohne“. */
  feldWaehlen(feld: AktionsFeld, wert: string | null): void {
    const { auswahl, busy, formular } = this.zustand;
    if (!auswahl || busy) return;
    const schluessel = FORMULAR_SCHLUESSEL[feld];
    this.setzen({ formular: { ...formular, [schluessel]: feld === 'slot' ? ((wert ?? 'tag') as VrAuswahl['slot']) : wert } });
  }

  /** Führt eine Zone des Aktionspanels aus — für Desktop-Maus und Controller-Laser gleich. */
  aktionsZone(zone: AktionsZone): Promise<void> {
    if (zone === 'speichern') return this.einsatzAnlegen();
    if (zone === 'stornieren') return this.einsatzStornieren();
    if (zone === 'umlegen') this.einsatzUmlegenStarten();
    else if (zone === 'schliessen') this.auswahlSchliessen();
    else {
      this.optionSchritt(zone.slice(0, zone.lastIndexOf('-')) as AktionsFeld, zone.endsWith('-weiter') ? 1 : -1);
    }
    return Promise.resolve();
  }

  auswahlSchliessen(): void {
    if (this.zustand.busy) return;
    this.schliessen();
  }

  /** Legt den Einsatz der Auswahl an bzw. speichert die Änderung; danach lädt die Wand neu. */
  async einsatzAnlegen(): Promise<void> {
    const s = this.zustand;
    if (!s.auswahl || s.busy || s.umlegen) return;
    const zeile = this.zeile(s.auswahl.zeileId);
    const { datum, einsatzId } = s.auswahl;
    if (!zeile) {
      this.schliessen({ meldung: { typ: 'fehler', text: 'Die Zeile gibt es in dieser Woche nicht mehr.' } });
      return;
    }
    const belegt = zeile.einsaetze.find((e) => e.datum === datum && e.slot === s.formular.slot && e.id !== einsatzId);
    if (belegt) {
      this.setzen({
        meldung: { typ: 'fehler', text: `In dieser Schicht liegt bereits ein Einsatz (${belegt.auftrag_name ?? 'ohne Auftrag'}).` },
      });
      return;
    }
    const alt = zeile.einsaetze.find((e) => e.id === einsatzId) ?? null;
    const payload = payloadFuer(zeile, datum, s.formular, alt);
    await this.ausfuehren(
      () => (einsatzId ? this.dienste.updateEinsatz(einsatzId, payload) : this.dienste.createEinsatz(payload)),
      einsatzId ? 'Einsatz geändert.' : 'Einsatz angelegt.',
      (id) => ({ auswahl: { zeileId: zeile.zeile_id, datum, slot: s.formular.slot, einsatzId: id } }),
    );
  }

  einsatzUmlegenStarten(): void {
    const { auswahl, busy, umlegen } = this.zustand;
    if (!auswahl?.einsatzId || busy || umlegen) return;
    this.setzen({
      umlegen: auswahl.einsatzId,
      auswahl: null,
      stornoBestaetigt: false,
      meldung: { typ: 'ok', text: 'Umlegen: Zielzelle anwählen.' },
    });
  }

  private async umsetzen(einsatzId: string, ziel: Zelle): Promise<void> {
    const einsatz = alleZeilen(this.zustand.board).flatMap((z) => z.einsaetze).find((e) => e.id === einsatzId);
    const zeile = this.zeile(ziel.zeileId);
    if (!einsatz || !zeile) {
      this.schliessen({ meldung: { typ: 'fehler', text: 'Der Einsatz lässt sich nicht mehr zuordnen.' } });
      return;
    }
    const payload = payloadFuer(zeile, ziel.datum, formularFuer(einsatz, zeile, this.zustand.board, ziel.slot), einsatz);
    await this.ausfuehren(
      () => this.dienste.updateEinsatz(einsatzId, payload),
      'Einsatz umgelegt.',
      (id) => ({ umlegen: null, auswahl: { ...ziel, einsatzId: id } }),
    );
  }

  async einsatzStornieren(): Promise<void> {
    const s = this.zustand;
    if (!s.auswahl?.einsatzId || s.busy) return;
    if (!s.stornoBestaetigt) {
      this.setzen({ stornoBestaetigt: true });
      return;
    }
    await this.ausfuehren(
      () => this.dienste.stornoEinsatz(s.auswahl?.einsatzId ?? ''),
      'Einsatz storniert.',
      () => ({ auswahl: null, stornoBestaetigt: false }),
    );
  }

  /** Führt eine Mutation aus, lädt danach die Wand neu und meldet den Ausgang im Raum. */
  private async ausfuehren(
    aktion: () => Promise<EinsatzOut | void>,
    okText: string,
    okTeil: (einsatzId: string | null) => Partial<VrRoomStand>,
  ): Promise<void> {
    this.setzen({ busy: true, meldung: null });
    try {
      const ergebnis = await aktion();
      this.setzen({ ...okTeil(ergebnis?.id ?? null), meldung: { typ: 'ok', text: okText } });
    } catch (err) {
      // Ohne Reload: die Wand zeigt weiter den letzten bekannten Stand.
      this.setzen({ busy: false, meldung: { typ: 'fehler', text: getErrorMessage(err) } });
      return;
    }
    await this.boardLaden();
    this.setzen({ busy: false });
  }

  async boardLaden(): Promise<void> {
    const { von, bis, nurKonflikte } = this.zustand;
    const folge = ++this.folge;
    this.setzen({ ladet: true, boardFehler: null });
    try {
      const board = await this.dienste.getBoard(von, bis, nurKonflikte ? { nur_konflikte: true } : {});
      if (folge === this.folge) this.setzen({ board });
    } catch (err) {
      if (folge === this.folge) this.setzen({ boardFehler: getErrorMessage(err) });
    } finally {
      if (folge === this.folge) this.setzen({ ladet: false });
    }
  }
}
