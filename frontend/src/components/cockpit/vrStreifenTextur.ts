/**
 * Texturen der schmalen Bögen (S-VR-Planer): Nav-Streifen unter der Wand, Werkzeug-Streifen
 * darüber und der Beschriftungsstreifen vor den Stationen. Jedes Feld liegt genau dort, wo
 * navAktionAt und toolAktionAt den Treffer auflösen.
 */
import { fokusEintraege, wandZeilen } from './vrBoardAuswahl';
import {
  type Flaeche,
  type Schrift,
  type VrFarben,
  flaecheHintergrund,
  kuerze,
  mitAlpha,
  pfeil,
  rahmen,
  rundeEcken,
  schreibe,
} from './vrCanvasBasis';
import { VR_QUICK_PORTALS, VR_STATIONS, type StationKey, type VrPanelId } from './vrPanels';
import type { VrRoomStand } from './vrRoomTypen';
import { VR_NAV_STRIP, VR_TOOL_STRIP, WERKZEUG_LABEL, ZEILEN_JE_WAND, type ToolAktion } from './vrWallLayout';

export const STREIFEN_BREITE = 3360;
export const STREIFEN_HOEHE = 320;
/** Ein Feld je Station, so breit wie ihr Abstand auf dem Streifen — mehr Platz als fünf Einzelschilder. */
export const LEISTE_BREITE = 3360;
export const LEISTE_HOEHE = 140;
const LEISTE_FELD = LEISTE_BREITE / VR_STATIONS.length;

type Zustand = 'aktiv' | 'normal' | 'gedimmt' | 'gefahr';

/** Feld mit Rand; der Zustand steckt in Füllung, Randstärke und Text, nicht nur in der Farbe. */
function feld(f: Flaeche, farben: VrFarben, x: number, w: number, zustand: Zustand): void {
  const { ctx, h } = f;
  const rand = zustand === 'aktiv' ? farben.accent : zustand === 'gefahr' ? farben.danger : farben.border;
  rundeEcken(ctx, x + 8, 18, w - 16, h - 36, 18);
  ctx.fillStyle = zustand === 'aktiv'
    ? mitAlpha(farben.accent, 0.2)
    : zustand === 'gefahr' ? mitAlpha(farben.danger, 0.1) : farben.sunken;
  ctx.fill();
  rahmen(ctx, x + 8, 18, w - 16, h - 36, zustand === 'normal' || zustand === 'gedimmt' ? 2 : 5, zustand === 'gedimmt' ? mitAlpha(rand, 0.4) : rand);
}

function schriftFarbe(farben: VrFarben, zustand: Zustand): string {
  if (zustand === 'aktiv') return farben.accentText;
  if (zustand === 'gefahr') return farben.danger;
  if (zustand === 'gedimmt') return mitAlpha(farben.textMuted, 0.55);
  return farben.text;
}

/** Acht Felder: die sechs Panels, „In 2D öffnen", „VR verlassen". */
export function zeichneNav(f: Flaeche, farben: VrFarben, schrift: Schrift, aktiv: VrPanelId): void {
  const { ctx, w, h } = f;
  flaecheHintergrund(f, farben);
  const breite = w / VR_NAV_STRIP.length;
  VR_NAV_STRIP.forEach((aktion, i) => {
    const panel = aktion.kind === 'panel' ? VR_QUICK_PORTALS.find((p) => p.id === aktion.id) : undefined;
    const zustand: Zustand = panel ? (panel.id === aktiv ? 'aktiv' : 'normal') : aktion.kind === 'leave-vr' ? 'gefahr' : 'normal';
    const text = panel?.label ?? (aktion.kind === 'open-2d' ? 'In 2D öffnen' : 'VR verlassen');
    feld(f, farben, i * breite, breite, zustand);
    schreibe(ctx, text, i * breite + breite / 2, h / 2 + 12, schrift(zustand === 'aktiv' ? 700 : 600, 31), schriftFarbe(farben, zustand), 'center', breite - 48);
  });
}

/** Fünf Felder über der Wand: Wochenblättern, Konfliktfilter, Zeilenblättern. */
export function zeichneWerkzeuge(f: Flaeche, farben: VrFarben, schrift: Schrift, stand: VrRoomStand): void {
  const { ctx, w, h } = f;
  flaecheHintergrund(f, farben);
  const breite = w / VR_TOOL_STRIP.length;
  const seiten = Math.max(1, Math.ceil(wandZeilen(stand.fokus, stand.board).length / ZEILEN_JE_WAND));
  const amRand: Record<ToolAktion, boolean> = {
    'woche-zurueck': false,
    'woche-vor': false,
    'nur-konflikte': false,
    'zeilen-zurueck': stand.zeilenSeite <= 0,
    'zeilen-vor': stand.zeilenSeite >= seiten - 1,
  };
  VR_TOOL_STRIP.forEach((aktion, i) => {
    const zustand: Zustand = aktion === 'nur-konflikte' && stand.nurKonflikte ? 'aktiv' : amRand[aktion] ? 'gedimmt' : 'normal';
    const farbe = schriftFarbe(farben, zustand);
    feld(f, farben, i * breite, breite, zustand);
    const text = aktion === 'nur-konflikte' && stand.nurKonflikte ? `✓ ${WERKZEUG_LABEL[aktion]}` : WERKZEUG_LABEL[aktion];
    schreibe(ctx, text, i * breite + breite / 2, h / 2 + 12, schrift(zustand === 'aktiv' ? 700 : 600, 34), farbe, 'center', breite - 170);
    const zurueck = aktion.endsWith('-zurueck');
    if (aktion !== 'nur-konflikte') pfeil(ctx, i * breite + (zurueck ? 60 : breite - 90), h / 2 - 16, 30, 32, zurueck ? -1 : 1, farbe);
  });
}

const ZAEHLWORT: Record<StationKey, [string, string]> = {
  worker: ['Mitarbeiter', 'Mitarbeiter'],
  crew: ['Kolonne', 'Kolonnen'],
  vehicle: ['Fahrzeug', 'Fahrzeuge'],
  machine: ['Maschine', 'Maschinen'],
  site: ['Auftrag', 'Aufträge'],
};

/** Lücke zwischen Name und Zahl im Feld einer Station. */
const ZAHL_ABSTAND = 28;
/** Freiraum links und rechts im Feld; dort liegt auch der Rand des Feldes. */
const FELD_RAND = 40;

/**
 * Beschriftungsstreifen vor den Stationen: je Station ein eigenes Feld, Name und Zahl als Paar
 * mittig darin. Eine Zahl am rechten Feldrand liest sich als Nachbar des nächsten Namens.
 */
export function zeichneStationenLeiste(f: Flaeche, farben: VrFarben, schrift: Schrift, stand: VrRoomStand): void {
  const { ctx, h } = f;
  flaecheHintergrund(f, farben);
  VR_STATIONS.forEach((station, i) => {
    const x = i * LEISTE_FELD;
    const fokus = stand.fokus?.station === station.key ? stand.fokus : null;
    const anzahl = fokusEintraege(station.key, stand.board).length;
    const detail = fokus && fokus.index >= 0 ? `${fokus.index + 1} / ${anzahl}` : String(anzahl);
    const labelFont = schrift(fokus ? 700 : 600, 72);
    const zahlFont = schrift(600, 80);
    ctx.font = zahlFont;
    const zahlBreite = ctx.measureText(detail).width;
    ctx.font = labelFont;
    const name = kuerze(ctx, anzahl === 1 ? ZAEHLWORT[station.key][0] : ZAEHLWORT[station.key][1], LEISTE_FELD - 2 * FELD_RAND - ZAHL_ABSTAND - zahlBreite);
    const nameBreite = ctx.measureText(name).width;
    const start = x + (LEISTE_FELD - nameBreite - ZAHL_ABSTAND - zahlBreite) / 2;
    feld(f, farben, x, LEISTE_FELD, fokus ? 'aktiv' : 'normal');
    schreibe(ctx, name, start, h / 2 + 22, labelFont, fokus ? farben.accentText : farben.text);
    schreibe(ctx, detail, start + nameBreite + ZAHL_ABSTAND, h / 2 + 22, zahlFont, fokus ? farben.accentText : farben.textMuted);
  });
}
