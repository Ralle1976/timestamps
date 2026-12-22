/**
 * Führt ein getroffenes Ziel aus: der Weg von Fläche bzw. Station (vrTreffer) zur Aktion des
 * Raum-Controllers — für Maus, Touch und Controller-Laser derselbe. Rein logisch, ohne three.
 */
import type { VrRoomController } from './vrRoomController';
import type { VrZiel } from './vrTreffer';

export interface ZielUmgebung {
  /** Navigiert in der 2D-App — die Wege, die den Leitstand verlassen. */
  route(route: string): void;
  /** Läuft eine XR-Session, endet „VR verlassen“ im Raum; sonst führt er zurück ins Cockpit. */
  xrAktiv: boolean;
}

export async function zielAusfuehren(raum: VrRoomController, ziel: VrZiel, umgebung: ZielUmgebung): Promise<void> {
  switch (ziel.art) {
    case 'station':
      raum.stationWaehlen(ziel.station);
      return;
    case 'zelle':
      raum.zelleWaehlen(ziel.zelle);
      return;
    case 'inbox':
      raum.inboxEintragWaehlen(ziel.index);
      return;
    case 'nav':
      if (ziel.aktion.kind === 'panel') raum.panelOeffnen(ziel.aktion.id);
      else if (ziel.aktion.kind === 'open-2d') umgebung.route(await raum.in2dOeffnen());
      else if (umgebung.xrAktiv) await raum.vrVerlassen();
      else umgebung.route('/cockpit');
      return;
    case 'werkzeug':
      if (ziel.aktion === 'woche-zurueck') await raum.woche(-1);
      else if (ziel.aktion === 'woche-vor') await raum.woche(1);
      else if (ziel.aktion === 'nur-konflikte') await raum.nurKonflikteUmschalten();
      else raum.zeilenSeite(ziel.aktion === 'zeilen-vor' ? 1 : -1);
      return;
    case 'aktion':
      await raum.aktionsZone(ziel.zone);
  }
}
