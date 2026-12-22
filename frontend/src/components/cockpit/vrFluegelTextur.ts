/**
 * Texturen der zwei Flügel neben der Wand (S-VR-Planer): rechts das Aktionspanel einer
 * gewählten Schichtzelle, links die Lage mit Kennzahlen und Stationsliste.
 * Die Schritte und Tasten liegen genau in den Zonen von aktionsZoneAt().
 */
import { alleZeilen, fokusEintraege } from './vrBoardAuswahl';
import {
  type Flaeche,
  type Schrift,
  type VrFarben,
  flaecheHintergrund,
  mitAlpha,
  pfeil,
  rahmen,
  rundeEcken,
  schreibe,
} from './vrCanvasBasis';
import { kalenderwoche, tagLabel, wocheLabel } from './vrKalender';
import { VR_STATIONS } from './vrPanels';
import type { VrRoomStand } from './vrRoomTypen';
import {
  AKTIONS_FELDER,
  AKTIONS_ZONEN,
  FELD_LABEL,
  SLOT_LABEL,
  type AktionsBereich,
  type AktionsFeld,
} from './vrWallLayout';

export const AKTION_BREITE = 1024;
export const AKTION_HOEHE = 640;
export const LAGE_BREITE = 1024;
export const LAGE_HOEHE = 768;

function zone(id: AktionsBereich['id']): AktionsBereich {
  const bereich = AKTIONS_ZONEN.find((z) => z.id === id);
  if (!bereich) throw new Error(`Unbekannte Aktionszone: ${id}`);
  return bereich;
}

type Variante = 'primaer' | 'normal' | 'gefahr' | 'gedimmt';

function taste(f: Flaeche, farben: VrFarben, schrift: Schrift, id: AktionsBereich['id'], text: string[], variante: Variante): void {
  const { ctx, w, h } = f;
  const z = zone(id);
  const x = z.x * w;
  const y = z.y * h;
  const breite = z.w * w;
  const hoehe = z.h * h;
  rundeEcken(ctx, x + 4, y + 4, breite - 8, hoehe - 8, 18);
  ctx.fillStyle = variante === 'primaer' ? farben.accent : variante === 'gefahr' ? mitAlpha(farben.danger, 0.18) : farben.sunken;
  ctx.fill();
  const rand = variante === 'primaer' ? farben.accent : variante === 'gefahr' ? farben.danger : farben.border;
  rahmen(ctx, x + 4, y + 4, breite - 8, hoehe - 8, variante === 'gedimmt' ? 2 : 4, variante === 'gedimmt' ? mitAlpha(rand, 0.4) : rand);
  const farbe = variante === 'primaer' ? farben.canvas : variante === 'gefahr' ? farben.danger : variante === 'gedimmt' ? mitAlpha(farben.textMuted, 0.55) : farben.text;
  const zeileHoehe = text.length > 1 ? 38 : 0;
  text.forEach((zeile, i) => {
    schreibe(ctx, zeile, x + breite / 2, y + hoehe / 2 + 12 + (i - (text.length - 1) / 2) * zeileHoehe, schrift(700, 34), farbe, 'center', breite - 24);
  });
}

function meldung(f: Flaeche, farben: VrFarben, schrift: Schrift, text: string, ok: boolean): void {
  const { ctx, w } = f;
  schreibe(ctx, `${ok ? '✓' : '×'} ${text}`, 40, 146, schrift(600, 30), ok ? farben.success : farben.danger, 'left', w - 80);
}

function einleitungsSeite(f: Flaeche, farben: VrFarben, schrift: Schrift, umlegen: boolean): void {
  const { ctx, w } = f;
  schreibe(ctx, umlegen ? 'Einsatz umlegen' : 'Einsatz planen', 40, 86, schrift(700, 46), farben.text);
  if (umlegen) {
    schreibe(ctx, 'Die Zielzelle liegt auf der Wand: Tag und Schicht der neuen Position antippen.', 40, 170, schrift(500, 32), farben.text, 'left', w - 80);
    taste(f, farben, schrift, 'schliessen', ['Abbrechen'], 'normal');
    return;
  }
  const schritte = [
    '1   Auf der Wand eine Schichtzelle antippen.',
    '2   Auftrag, Kolonne, Maschine und Schicht stellen.',
    '3   Speichern — die Wand lädt sofort neu.',
  ];
  schritte.forEach((text, i) => schreibe(ctx, text, 40, 190 + i * 62, schrift(500, 32), farben.text, 'left', w - 80));
  ctx.fillStyle = farben.border;
  ctx.fillRect(40, 400, w - 80, 2);
  schreibe(ctx, 'Bedienung', 40, 452, schrift(700, 28), farben.textMuted);
  schreibe(ctx, 'Desktop: Klick oder ziehen, um umzusehen.', 40, 500, schrift(500, 28), farben.textMuted, 'left', w - 80);
  schreibe(ctx, 'Controller: Laser auf die Fläche richten, Trigger drücken.', 40, 544, schrift(500, 28), farben.textMuted, 'left', w - 80);
}

function feldWert(stand: VrRoomStand, feld: AktionsFeld): string {
  const optionen = stand.board?.optionen;
  const formular = stand.formular;
  if (feld === 'slot') return SLOT_LABEL[formular.slot];
  const liste = feld === 'auftrag' ? optionen?.auftraege : feld === 'kolonne' ? optionen?.kolonnen : optionen?.maschinen;
  const id = feld === 'auftrag' ? formular.auftrag_id : feld === 'kolonne' ? formular.kolonne_id : formular.maschine_id;
  return (id ? liste?.find((o) => o.id === id)?.name : undefined) ?? `Ohne ${FELD_LABEL[feld]}`;
}

function schritt(f: Flaeche, farben: VrFarben, schrift: Schrift, id: AktionsBereich['id'], richtung: -1 | 1, aktiv: boolean): void {
  const { ctx, w, h } = f;
  const z = zone(id);
  const x = z.x * w;
  const y = z.y * h;
  const breite = z.w * w;
  const hoehe = z.h * h;
  rundeEcken(ctx, x + 3, y + 3, breite - 6, hoehe - 6, 12);
  ctx.fillStyle = aktiv ? mitAlpha(farben.accent, 0.16) : farben.sunken;
  ctx.fill();
  rahmen(ctx, x + 3, y + 3, breite - 6, hoehe - 6, aktiv ? 4 : 2, aktiv ? farben.accent : mitAlpha(farben.border, 0.5));
  pfeil(ctx, x + breite / 2 - 11, y + hoehe / 2 - 14, 22, 28, richtung, aktiv ? farben.accentText : mitAlpha(farben.textMuted, 0.5));
}

/** Aktionspanel: Kopf mit Zelle und Meldung, vier Felder mit Schritten, vier Tasten. */
export function zeichneAktion(f: Flaeche, farben: VrFarben, schrift: Schrift, stand: VrRoomStand): void {
  const { ctx, w } = f;
  flaecheHintergrund(f, farben);
  const { auswahl, umlegen, meldung: hinweis } = stand;
  if (!auswahl) {
    einleitungsSeite(f, farben, schrift, umlegen !== null);
    return;
  }
  const zeile = alleZeilen(stand.board).find((z) => z.zeile_id === auswahl.zeileId);
  const neu = !auswahl.einsatzId;
  const mitarbeiter = zeile?.ressource_typ === 'mitarbeiter';
  schreibe(ctx, neu ? 'Einsatz anlegen' : 'Einsatz bearbeiten', 40, 62, schrift(700, 42), farben.text);
  schreibe(ctx, `${zeile?.name ?? ''} · ${tagLabel(auswahl.datum)} · ${SLOT_LABEL[auswahl.slot]}`, 40, 104, schrift(500, 28), farben.textMuted, 'left', w - 80);
  if (hinweis) meldung(f, farben, schrift, hinweis.text, hinweis.typ === 'ok');
  else schreibe(ctx, neu ? 'Neuer Einsatz in der gewählten Schicht.' : 'Änderungen speichern, umlegen oder stornieren.', 40, 146, schrift(500, 30), farben.textMuted, 'left', w - 80);

  AKTIONS_FELDER.forEach((feld, i) => {
    const y = (0.255 + i * 0.12) * AKTION_HOEHE;
    const aktiv = mitarbeiter || (feld !== 'kolonne' && feld !== 'maschine');
    schreibe(ctx, FELD_LABEL[feld], 40, y + 44, schrift(600, 30), aktiv ? farben.textMuted : mitAlpha(farben.textMuted, 0.5));
    schreibe(ctx, aktiv ? feldWert(stand, feld) : '—', 770, y + 46, schrift(700, 36), aktiv ? farben.text : mitAlpha(farben.textMuted, 0.5), 'right', 400);
    schritt(f, farben, schrift, `${feld}-zurueck`, -1, aktiv);
    schritt(f, farben, schrift, `${feld}-weiter`, 1, aktiv);
  });

  taste(f, farben, schrift, 'speichern', [neu ? 'Anlegen' : 'Speichern'], 'primaer');
  const bestaetigt = stand.stornoBestaetigt;
  taste(f, farben, schrift, 'umlegen', ['Umlegen'], neu ? 'gedimmt' : 'normal');
  taste(f, farben, schrift, 'stornieren', bestaetigt ? ['Wirklich', 'stornieren?'] : ['Stornieren'], neu ? 'gedimmt' : bestaetigt ? 'gefahr' : 'normal');
  taste(f, farben, schrift, 'schliessen', ['Schließen'], 'normal');
}

function karte(f: Flaeche, farben: VrFarben, schrift: Schrift, x: number, y: number, label: string, wert: string, ton: string): void {
  const { ctx } = f;
  const breite = (f.w - 80 - 28) / 3;
  const hoehe = 112;
  rundeEcken(ctx, x, y, breite, hoehe, 14);
  ctx.fillStyle = farben.sunken;
  ctx.fill();
  ctx.fillStyle = ton;
  ctx.fillRect(x, y + 14, 8, hoehe - 28);
  schreibe(ctx, label, x + 30, y + 44, schrift(600, 26), farben.textMuted, 'left', breite - 50);
  schreibe(ctx, wert, x + 30, y + 94, schrift(700, 46), ton, 'left', breite - 50);
}

type KartenTon = 'normal' | 'akzent' | 'ok' | 'warnung' | 'gefahr';
const KARTEN_TON: Record<KartenTon, (farben: VrFarben) => string> = {
  normal: (f) => f.text,
  akzent: (f) => f.accent,
  ok: (f) => f.success,
  warnung: (f) => f.warning,
  gefahr: (f) => f.danger,
};

/** Die sechs Kennzahlen der Lage — rein logisch; eine Teil-Antwort des KPI-Endpunkts ergibt Striche. */
export function lageKarten(stand: VrRoomStand): { label: string; wert: string; ton: KartenTon }[] {
  const k = stand.kpi;
  const antraege = k?.antraege;
  const offeneSchichten = k?.heute?.offene_schichten;
  const urlaub = k?.urlaub;
  const ueberstunden = k?.ueberstunden_stunden;
  const konflikte = alleZeilen(stand.board).flatMap((z) => z.konflikte);
  const hart = konflikte.filter((c) => c.hart !== false).length;
  const anzahl = (n: number | undefined): string => (n === undefined ? '–' : String(n));
  const stunden = (n: number | undefined): string => (n === undefined ? '–' : `${n.toFixed(1)} h`);
  const tage = (n: number | undefined): string => (n === undefined ? '–' : `${n.toFixed(0)} Tage`);
  return [
    { label: 'Im Dienst', wert: anzahl(k?.mitarbeiter?.heute_im_dienst), ton: 'akzent' },
    { label: 'Offene Schichten heute', wert: anzahl(offeneSchichten), ton: offeneSchichten ? 'warnung' : 'ok' },
    { label: 'Anträge offen', wert: `${anzahl(antraege?.offen)} · ${antraege?.krank ?? 0} krank`, ton: 'normal' },
    { label: 'Konflikte dieser Woche', wert: `${konflikte.length} · ${hart} hart`, ton: hart > 0 ? 'gefahr' : 'ok' },
    { label: 'Überstunden', wert: stunden(ueberstunden), ton: 'normal' },
    { label: 'Resturlaub', wert: tage(urlaub?.resturlaub_tage), ton: 'normal' },
  ];
}

/** Lagepanel: Kalender, sechs Kennzahlen und die fünf Stationen mit ihrem Fokus. */
export function zeichneLage(f: Flaeche, farben: VrFarben, schrift: Schrift, stand: VrRoomStand, heute: string): void {
  const { ctx, w, h } = f;
  flaecheHintergrund(f, farben);
  schreibe(ctx, 'Lage', 40, 76, schrift(700, 46), farben.text);
  schreibe(ctx, `KW ${kalenderwoche(stand.von)} · ${tagLabel(heute)}`, w - 40, 74, schrift(500, 30), farben.textMuted, 'right');

  lageKarten(stand).forEach(
    (eintrag, i) =>
      karte(f, farben, schrift, 40 + (i % 3) * ((w - 80 - 28) / 3 + 14), 106 + Math.floor(i / 3) * 126, eintrag.label, eintrag.wert, KARTEN_TON[eintrag.ton](farben)),
  );
  if (stand.kpiFehler) {
    rundeEcken(ctx, 40, 106, w - 80, 80, 14);
    ctx.fillStyle = mitAlpha(farben.danger, 0.1);
    ctx.fill();
    rahmen(ctx, 40, 106, w - 80, 80, 3, farben.danger);
    schreibe(ctx, `Kennzahlen nicht verfügbar: ${stand.kpiFehler}`, 64, 156, schrift(600, 28), farben.danger, 'left', w - 128);
  }

  const y0 = 386;
  VR_STATIONS.forEach((station, i) => {
    const fokus = stand.fokus?.station === station.key ? stand.fokus : null;
    const anzahl = fokusEintraege(station.key, stand.board).length;
    const y = y0 + i * 64;
    rundeEcken(ctx, 40, y, w - 80, 56, 12);
    ctx.fillStyle = fokus ? mitAlpha(farben.accent, 0.16) : farben.sunken;
    ctx.fill();
    if (fokus) {
      ctx.fillStyle = farben.accent;
      ctx.fillRect(40, y, 10, 56);
    }
    schreibe(ctx, station.label, 68, y + 38, schrift(fokus ? 700 : 500, 30), fokus ? farben.accentText : farben.text, 'left', 560);
    const rechts = fokus
      ? fokus.index >= 0 ? `Eintrag ${fokus.index + 1} von ${anzahl}` : 'Überblick'
      : anzahl === 1 ? '1 Eintrag' : `${anzahl} Einträge`;
    schreibe(ctx, rechts, w - 60, y + 38, schrift(500, 28), fokus ? farben.accentText : farben.textMuted, 'right');
  });
  schreibe(ctx, `${wocheLabel(stand.von, stand.bis)} · Station antippen filtert die Wand, erneut antippen wählt den nächsten Eintrag.`, 40, h - 22, schrift(500, 24), farben.textMuted, 'left', w - 80);
}
