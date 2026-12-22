/**
 * Auswahl der Wand-Zeilen nach Stations-Fokus und die Konflikt-Liste der
 * In-VR-Inbox (S-VR-Planer). Rein rechnerisch, ohne three oder DOM.
 */
import type { BoardResponse, KonfliktOut, Slot, ZeileOut } from '../../services/planungstafelService';
import { VR_STATIONS, type StationKey } from './vrPanels';
import { SLOT_REIHENFOLGE, ZEILEN_JE_WAND } from './vrWallLayout';

export interface VrFokus {
  station: StationKey;
  /** -1: Überblick der Station, sonst der Index des gewählten Eintrags. */
  index: number;
}

export interface FokusEintrag {
  id: string;
  name: string;
}

export interface KonfliktEintrag {
  zeile: ZeileOut;
  konflikt: KonfliktOut;
}

export function alleZeilen(board: BoardResponse | null): ZeileOut[] {
  return board ? [...board.zeilen, ...board.ressourcen_zeilen] : [];
}

const zeileEintrag = ({ zeile_id, name }: ZeileOut): FokusEintrag => ({ id: zeile_id, name });

/** Einträge, die eine Station durchläuft — ihre IDs sind zugleich der Zeilen-Filter. */
export function fokusEintraege(station: StationKey, board: BoardResponse | null): FokusEintrag[] {
  const optionen = board?.optionen;
  switch (station) {
    case 'worker':
      return board?.zeilen.map(zeileEintrag) ?? [];
    case 'crew':
      return optionen?.kolonnen.map(({ id, name }) => ({ id, name })) ?? [];
    case 'vehicle':
      return alleZeilen(board).filter((z) => z.ressource_typ === 'fahrzeug').map(zeileEintrag);
    case 'machine':
      return alleZeilen(board).filter((z) => z.ressource_typ === 'maschine').map(zeileEintrag);
    case 'site':
      return optionen?.auftraege.map(({ id, name }) => ({ id, name })) ?? [];
  }
}

function zeilenDerStation(station: StationKey, eintragId: string, alle: ZeileOut[]): ZeileOut[] {
  switch (station) {
    case 'worker':
    case 'vehicle':
    case 'machine':
      return alle.filter((z) => z.zeile_id === eintragId);
    case 'crew':
      return alle.filter((z) => z.kolonne_id === eintragId);
    case 'site':
      return alle.filter((z) => z.einsaetze.some((e) => e.auftrag_id === eintragId));
  }
}

/** Zeilen, die zur Station gehören, bevor ein einzelner Eintrag gewählt ist. */
function uebersicht(station: StationKey, alle: ZeileOut[], board: BoardResponse | null): ZeileOut[] {
  switch (station) {
    case 'worker':
    case 'crew':
      return board?.zeilen ?? [];
    case 'vehicle':
      return alle.filter((z) => z.ressource_typ === 'fahrzeug');
    case 'machine':
      return alle.filter((z) => z.ressource_typ === 'maschine');
    case 'site':
      return alle.filter((z) => z.einsaetze.some((e) => e.auftrag_id));
  }
}

/** Zeilen der Wand: ohne Fokus alle, mit Fokus die der Station (Index -1 = Überblick). */
export function wandZeilen(fokus: VrFokus | null, board: BoardResponse | null): ZeileOut[] {
  const alle = alleZeilen(board);
  if (!fokus) return alle;
  if (fokus.index < 0) return uebersicht(fokus.station, alle, board);
  const eintrag = fokusEintraege(fokus.station, board)[fokus.index];
  // Der Eintrag ist weg (Woche gewechselt, Daten geändert): Überblick statt leerer Wand.
  return eintrag ? zeilenDerStation(fokus.station, eintrag.id, alle) : uebersicht(fokus.station, alle, board);
}

export function wandSeite(zeilen: ZeileOut[], seite: number): ZeileOut[] {
  return zeilen.slice(seite * ZEILEN_JE_WAND, (seite + 1) * ZEILEN_JE_WAND);
}

/** Titel des Fokus-Panels, z. B. „Kolonnen · Kolonne A“. */
export function fokusTitel(fokus: VrFokus | null, board: BoardResponse | null): string {
  if (!fokus) return '';
  const station = VR_STATIONS.find((s) => s.key === fokus.station)?.label ?? '';
  const eintrag = fokus.index >= 0 ? fokusEintraege(fokus.station, board)[fokus.index] : undefined;
  return eintrag ? `${station} · ${eintrag.name}` : station;
}

export interface StationAnzeige {
  key: StationKey;
  label: string;
  /** Zahl der Einträge; mit Fokus „n / Anzahl“ oder „Anzahl im Überblick“ — wie die Leiste im Raum. */
  detail: string;
  aktiv: boolean;
}

/** Lesbare Fassung der fünf Stationen für den 2D-Block unter der Bühne. */
export function stationsAnzeige(fokus: VrFokus | null, board: BoardResponse | null): StationAnzeige[] {
  return VR_STATIONS.map((station) => {
    const anzahl = fokusEintraege(station.key, board).length;
    const gewaehlt = fokus?.station === station.key ? fokus : null;
    return {
      key: station.key,
      label: station.label,
      detail: gewaehlt ? (gewaehlt.index >= 0 ? `${gewaehlt.index + 1} / ${anzahl}` : `${anzahl} im Überblick`) : String(anzahl),
      aktiv: !!gewaehlt,
    };
  });
}

export function konfliktEintraege(board: BoardResponse | null): KonfliktEintrag[] {
  return alleZeilen(board).flatMap((zeile) => zeile.konflikte.map((konflikt) => ({ zeile, konflikt })));
}

const konfliktRang = ({ konflikt: k }: KonfliktEintrag): [number, string, number] => [
  k.hart !== false ? 0 : 1,
  k.datum,
  SLOT_REIHENFOLGE.indexOf(k.slot as Slot),
];

/** Reihenfolge der Konflikt-Inbox: harte Konflikte zuerst, dann nach Datum und Schicht. */
export function inboxListe(board: BoardResponse | null): KonfliktEintrag[] {
  return konfliktEintraege(board).sort((a, b) => {
    const ra = konfliktRang(a);
    const rb = konfliktRang(b);
    return ra[0] - rb[0] || ra[1].localeCompare(rb[1]) || ra[2] - rb[2];
  });
}
