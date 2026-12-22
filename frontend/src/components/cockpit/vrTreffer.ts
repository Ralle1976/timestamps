/**
 * Treffer-Auflösung des VR-Leitstands (S-VR-Planer): Maus und Controller-Laser landen
 * als Rolle + UV bzw. Station hier und werden auf genau die Aktion aufgelöst, die auf
 * der Fläche gezeichnet wurde. Rein rechnerisch, ohne three oder DOM.
 */
import { alleZeilen, inboxListe, wandSeite, wandZeilen } from './vrBoardAuswahl';
import { tagLabel, tageZwischen } from './vrKalender';
import { VR_STATIONS, type StationKey } from './vrPanels';
import type { VrRoomStand } from './vrRoomTypen';
import {
  SLOT_LABEL,
  aktionsLabel,
  aktionsZoneAt,
  inboxEintragAt,
  navAktionAt,
  toolAktionAt,
  wandZelleAt,
  type AktionsZone,
  type NavAktion,
  type ToolAktion,
  type Uv,
  WERKZEUG_LABEL,
  type Zelle,
} from './vrWallLayout';

/** Rollen der Anzeige-Flächen; die Bogen-Flächen werden von innen gesehen. */
export type Rolle = 'wand' | 'inbox' | 'info' | 'nav' | 'werkzeug' | 'aktion' | 'lage';
export const BOEGEN_ROLLEN: readonly Rolle[] = ['wand', 'inbox', 'info', 'nav', 'werkzeug'];

export type VrZiel =
  | { art: 'station'; station: StationKey }
  | { art: 'zelle'; zelle: Zelle }
  | { art: 'inbox'; index: number }
  | { art: 'nav'; aktion: NavAktion }
  | { art: 'werkzeug'; aktion: ToolAktion }
  | { art: 'aktion'; zone: AktionsZone };

export function zielFuerTreffer(rolle: Rolle | null, uv: Uv, station: StationKey | null, stand: VrRoomStand): VrZiel | null {
  if (rolle === 'wand') {
    const zeilen = wandSeite(wandZeilen(stand.fokus, stand.board), stand.zeilenSeite).map((z) => z.zeile_id);
    const zelle = wandZelleAt(uv, tageZwischen(stand.von, stand.bis), zeilen);
    return zelle ? { art: 'zelle', zelle } : null;
  }
  if (rolle === 'inbox') {
    const index = inboxEintragAt(uv, inboxListe(stand.board).length);
    return index === null ? null : { art: 'inbox', index };
  }
  if (rolle === 'nav') {
    const aktion = navAktionAt(uv);
    return aktion ? { art: 'nav', aktion } : null;
  }
  if (rolle === 'werkzeug') {
    const aktion = toolAktionAt(uv);
    return aktion ? { art: 'werkzeug', aktion } : null;
  }
  if (rolle === 'aktion') {
    const zone = aktionsZoneAt(uv);
    return zone ? { art: 'aktion', zone } : null;
  }
  return station ? { art: 'station', station } : null;
}

const NAV_LABEL: Record<Exclude<NavAktion, { kind: 'panel' }>['kind'], string> = { 'open-2d': 'In 2D öffnen', 'leave-vr': 'VR verlassen' };

/** Kurzname eines Ziels für die Hover-Zeile unter der Bühne. */
export function zielLabel(ziel: VrZiel, stand: VrRoomStand): string {
  switch (ziel.art) {
    case 'station':
      return `Station: ${VR_STATIONS.find((s) => s.key === ziel.station)?.label ?? ''}`;
    case 'zelle': {
      const zeile = alleZeilen(stand.board).find((z) => z.zeile_id === ziel.zelle.zeileId);
      return `Zelle: ${zeile?.name ?? ''} · ${tagLabel(ziel.zelle.datum)} · ${SLOT_LABEL[ziel.zelle.slot]}`;
    }
    case 'inbox':
      return 'Konflikt-Inbox: Eintrag in der Wand öffnen';
    case 'nav':
      return ziel.aktion.kind === 'panel' ? 'Panel wechseln' : NAV_LABEL[ziel.aktion.kind];
    case 'werkzeug':
      return ziel.aktion === 'nur-konflikte' ? 'Filter: nur Konflikte' : WERKZEUG_LABEL[ziel.aktion];
    case 'aktion':
      return aktionsLabel(ziel.zone);
  }
}
