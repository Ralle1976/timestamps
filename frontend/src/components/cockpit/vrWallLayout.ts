/**
 * Layout und Treffer-Auflösung der VR-Leitstand-Flächen (S-VR-Planer).
 * Rein rechnerisch: Zeichnung und Raycast teilen sich dieselben Anteile, damit ein
 * Klick genau die Zelle trifft, die gezeichnet wurde. uv kommt im three-Format
 * (Ursprung unten links); die Anteile gelten mit Ursprung oben links.
 */
import type { Slot } from '../../services/planungstafelService';
import type { StationKey, VrPanelId } from './vrPanels';

export const SLOT_REIHENFOLGE: readonly Slot[] = ['tag', 'frueh', 'spaet', 'nacht'];
export const SLOT_LABEL: Record<Slot, string> = { tag: 'Tag', frueh: 'Früh', spaet: 'Spät', nacht: 'Nacht' };
/** Schichtplan-Layout der Wand: Zeilen = Ressourcen mit je vier Schicht-Unterzeilen, Spalten = Tage. */
export const SCHICHTEN_JE_ZEILE = SLOT_REIHENFOLGE.length;
/** Ressourcen je Wandseite — weitere blättert die Zeilenseite um. */
export const ZEILEN_JE_WAND = 6;
export const WAND = { name: 0.17, kopfBis: 0.27, fussVon: 0.945 } as const;
export const INBOX_EINTRAEGE = 12;
export const INBOX = { kopfBis: 0.2, fussVon: 0.94 } as const;

export interface Uv {
  x: number;
  y: number;
}

export interface Zelle {
  zeileId: string;
  datum: string;
  slot: Slot;
}

export function wandZelleAt(uv: Uv, tage: readonly string[], zeilen: readonly string[]): Zelle | null {
  const oben = 1 - uv.y;
  const unterzeile = Math.floor(
    ((oben - WAND.kopfBis) / (WAND.fussVon - WAND.kopfBis)) * ZEILEN_JE_WAND * SCHICHTEN_JE_ZEILE,
  );
  const reihe = Math.floor(unterzeile / SCHICHTEN_JE_ZEILE);
  if (uv.x < WAND.name || uv.x >= 1 || reihe < 0 || reihe >= ZEILEN_JE_WAND) return null;
  const spalte = Math.floor(((uv.x - WAND.name) / (1 - WAND.name)) * tage.length);
  const zeileId = zeilen[reihe];
  if (!zeileId || spalte >= tage.length) return null;
  return {
    zeileId,
    datum: tage[spalte],
    slot: SLOT_REIHENFOLGE[unterzeile % SCHICHTEN_JE_ZEILE],
  };
}

export function inboxEintragAt(uv: Uv, anzahl: number): number | null {
  const oben = 1 - uv.y;
  if (oben < INBOX.kopfBis || oben >= INBOX.fussVon) return null;
  const index = Math.floor(((oben - INBOX.kopfBis) / (INBOX.fussVon - INBOX.kopfBis)) * INBOX_EINTRAEGE);
  return index < anzahl ? index : null;
}

export type NavAktion =
  | { kind: 'panel'; id: VrPanelId }
  | { kind: 'open-2d' }
  | { kind: 'leave-vr' };

/** Nav-Streifen unter der Wand: sechs Panels, dann die zwei Wege raus aus VR. */
export const VR_NAV_STRIP: readonly NavAktion[] = [
  { kind: 'panel', id: 'planer' },
  { kind: 'panel', id: 'inbox' },
  { kind: 'panel', id: 'auswertung' },
  { kind: 'panel', id: 'audit' },
  { kind: 'panel', id: 'integrationen' },
  { kind: 'panel', id: 'hilfe' },
  { kind: 'open-2d' },
  { kind: 'leave-vr' },
];

export function navAktionAt(uv: Uv): NavAktion | null {
  if (uv.x < 0 || uv.x >= 1) return null;
  return VR_NAV_STRIP[Math.floor(uv.x * VR_NAV_STRIP.length)] ?? null;
}

export type ToolAktion = 'woche-zurueck' | 'woche-vor' | 'nur-konflikte' | 'zeilen-zurueck' | 'zeilen-vor';
export const VR_TOOL_STRIP: readonly ToolAktion[] = [
  'woche-zurueck', 'woche-vor', 'nur-konflikte', 'zeilen-zurueck', 'zeilen-vor',
];

export function toolAktionAt(uv: Uv): ToolAktion | null {
  if (uv.x < 0 || uv.x >= 1) return null;
  return VR_TOOL_STRIP[Math.floor(uv.x * VR_TOOL_STRIP.length)] ?? null;
}

export const AKTIONS_FELDER = ['auftrag', 'kolonne', 'maschine', 'slot'] as const;
export type AktionsFeld = (typeof AKTIONS_FELDER)[number];
export type AktionsZone =
  | `${AktionsFeld}-zurueck`
  | `${AktionsFeld}-weiter`
  | 'speichern'
  | 'umlegen'
  | 'stornieren'
  | 'schliessen';

export interface AktionsBereich {
  id: AktionsZone;
  x: number;
  y: number;
  w: number;
  h: number;
}

/** Zonen des In-World-Aktionspanels: vier Felder mit ◂ ▸-Schritten, darunter die Tasten. */
export const AKTIONS_ZONEN: readonly AktionsBereich[] = [
  ...AKTIONS_FELDER.flatMap((feld, i) => {
    const y = 0.255 + i * 0.12;
    return [
      { id: `${feld}-zurueck`, x: 0.77, y, w: 0.105, h: 0.1 },
      { id: `${feld}-weiter`, x: 0.885, y, w: 0.105, h: 0.1 },
    ] as const;
  }),
  ...(['speichern', 'umlegen', 'stornieren', 'schliessen'] as const).map((id, i) => ({
    id, x: 0.02 + i * 0.245, y: 0.755, w: 0.225, h: 0.21,
  })),
];

export function aktionsZoneAt(uv: Uv): AktionsZone | null {
  const oben = 1 - uv.y;
  for (const zone of AKTIONS_ZONEN) {
    if (uv.x >= zone.x && uv.x < zone.x + zone.w && oben >= zone.y && oben < zone.y + zone.h) {
      return zone.id;
    }
  }
  return null;
}

export const FELD_LABEL: Record<AktionsFeld, string> = { auftrag: 'Auftrag', kolonne: 'Kolonne', maschine: 'Maschine', slot: 'Schicht' };

export const WERKZEUG_LABEL: Record<ToolAktion, string> = {
  'woche-zurueck': 'Woche zurück',
  'woche-vor': 'Woche vor',
  'nur-konflikte': 'Nur Konflikte',
  'zeilen-zurueck': 'Zeilen zurück',
  'zeilen-vor': 'Zeilen vor',
};

/** Beschriftung einer Aktionszone — für Taste, Hover-Zeile und Sprachausgabe. */
export function aktionsLabel(zone: AktionsZone): string {
  if (zone === 'speichern') return 'Speichern';
  if (zone === 'umlegen') return 'Umlegen';
  if (zone === 'stornieren') return 'Stornieren';
  if (zone === 'schliessen') return 'Schließen';
  const feld = zone.slice(0, zone.lastIndexOf('-')) as AktionsFeld;
  return `${FELD_LABEL[feld]} ${zone.endsWith('-weiter') ? 'weiter' : 'zurück'}`;
}

interface StationTraeger {
  userData: Record<string, unknown>;
  parent: StationTraeger | null;
}

/** Läuft vom getroffenen Mesh nach oben bis zur Gruppe, die die Station trägt. */
export function stationFuerObjekt(objekt: StationTraeger | null): StationKey | null {
  let o = objekt;
  while (o) {
    const station = o.userData.station;
    if (station) return station as StationKey;
    o = o.parent;
  }
  return null;
}
