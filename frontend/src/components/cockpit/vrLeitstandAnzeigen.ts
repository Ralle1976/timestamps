/**
 * Die Anzeige-Flächen des Leitstands: gekrümmte Bögen, zwei Flügel und der Beschriftungsstreifen
 * der Stationen mit Canvas-Texturen. Jede Textur wird einmal angelegt und nur neu gezeichnet, wenn
 * sich ihre Daten geändert haben — im Ruhezustand zeichnet nichts (0 Hz).
 */
import * as THREE from 'three';
import { type Flaeche, type Schrift, type VrFarben, flaeche, textur } from './vrCanvasBasis';
import { AKTION_BREITE, AKTION_HOEHE, LAGE_BREITE, LAGE_HOEHE, zeichneAktion, zeichneLage } from './vrFluegelTextur';
import { INBOX_TEX_BREITE, INBOX_TEX_HOEHE, zeichneInbox } from './vrInboxTextur';
import { INFO_TEX_BREITE, INFO_TEX_HOEHE, zeichneInfo, type InfoPanelId } from './vrInfoTextur';
import { BOEGEN, bogen } from './vrLeitstandRaum';
import type { VrPanelId } from './vrPanels';
import type { VrRoomStand } from './vrRoomTypen';
import { STATION_Y } from './vrStations';
import { LEISTE_BREITE, LEISTE_HOEHE, STREIFEN_BREITE, STREIFEN_HOEHE, zeichneNav, zeichneStationenLeiste, zeichneWerkzeuge } from './vrStreifenTextur';
import { BOEGEN_ROLLEN, type Rolle } from './vrTreffer';
import { WAND_TEX_BREITE, WAND_TEX_HOEHE, zeichneWand } from './vrWandTextur';

/** Flächen mit Textur: die Ziele aus vrTreffer plus der Stationsstreifen, der nur zeigt. */
type TexturRolle = Rolle | 'stationen';

const ROLLEN: readonly TexturRolle[] = [...BOEGEN_ROLLEN, 'aktion', 'lage', 'stationen'];

/** Beschriftungsstreifen auf der Deckplatte vor den Stationen: überdeckt die Stationen-Winkel (±34°) je zur Hälfte. */
const LEISTE = { radius: 1.02, hoehe: 0.07, winkel: 86 } as const;

const GROESSE: Record<TexturRolle, readonly [number, number]> = {
  wand: [WAND_TEX_BREITE, WAND_TEX_HOEHE],
  inbox: [INBOX_TEX_BREITE, INBOX_TEX_HOEHE],
  info: [INFO_TEX_BREITE, INFO_TEX_HOEHE],
  nav: [STREIFEN_BREITE, STREIFEN_HOEHE],
  werkzeug: [STREIFEN_BREITE, STREIFEN_HOEHE],
  aktion: [AKTION_BREITE, AKTION_HOEHE],
  lage: [LAGE_BREITE, LAGE_HOEHE],
  stationen: [LEISTE_BREITE, LEISTE_HOEHE],
};

/** Welche Stand-Felder eine Fläche ändern — alles andere löst kein Neuzeichnen aus. */
const FELDER: Record<TexturRolle, readonly (keyof VrRoomStand)[]> = {
  wand: ['board', 'boardFehler', 'ladet', 'von', 'bis', 'fokus', 'zeilenSeite', 'auswahl', 'umlegen', 'nurKonflikte'],
  inbox: ['board', 'boardFehler', 'von', 'bis'],
  info: ['kpi', 'kpiFehler', 'apiKeys', 'apiKeysFehler', 'activeVrPanel'],
  nav: ['activeVrPanel'],
  werkzeug: ['board', 'fokus', 'zeilenSeite', 'nurKonflikte'],
  aktion: ['auswahl', 'formular', 'umlegen', 'meldung', 'stornoBestaetigt', 'board'],
  lage: ['kpi', 'kpiFehler', 'fokus', 'board', 'von', 'bis'],
  stationen: ['fokus', 'board'],
};

function istInfo(id: VrPanelId): id is InfoPanelId {
  return id !== 'planer' && id !== 'inbox';
}

interface Anzeige {
  f: Flaeche;
  tex: THREE.CanvasTexture;
  material: THREE.MeshBasicMaterial;
}

export class VrAnzeigen {
  /** Alle bedienbaren Flächen für den Raycaster. */
  readonly pickbar: THREE.Object3D[] = [];
  private readonly halter = new Map<TexturRolle, THREE.Object3D>();
  private readonly anzeige = new Map<TexturRolle, Anzeige>();
  private zuletzt: VrRoomStand | null = null;

  constructor(
    eltern: THREE.Group,
    private readonly farben: VrFarben,
    private readonly schrift: Schrift,
    private readonly heute: string,
    anisotropie: number,
  ) {
    for (const rolle of BOEGEN_ROLLEN) {
      const teil = rolle === 'nav' || rolle === 'werkzeug' ? BOEGEN[rolle] : BOEGEN.wand;
      const anzeige = this.anlegen(GROESSE[rolle], anisotropie, true);
      const mesh = bogen(teil.radius, teil.hoehe, teil.winkel, anzeige.material);
      mesh.position.y = teil.mitteY;
      // Von innen läuft U von rechts nach links: Treffer spiegeln deshalb ihre U-Koordinate.
      mesh.userData = { rolle, gespiegelt: true };
      eltern.add(mesh);
      this.halten(rolle, mesh, anzeige);
      this.pickbar.push(mesh);
    }
    this.fluegel('aktion', GROESSE.aktion, 1.32, -52, eltern, anisotropie);
    this.fluegel('lage', GROESSE.lage, -1.32, 52, eltern, anisotropie);
    // Der Streifen vor den Stationen zeigt nur, er ist kein Ziel.
    const leiste = this.anlegen(GROESSE.stationen, anisotropie, true);
    const leistenMesh = bogen(LEISTE.radius, LEISTE.hoehe, LEISTE.winkel, leiste.material);
    leistenMesh.position.y = STATION_Y + LEISTE.hoehe / 2 + 0.002;
    eltern.add(leistenMesh);
    this.halten('stationen', leistenMesh, leiste);
  }

  /** Zeigt die Flächen des gewählten Panels und zeichnet nur die mit geänderten Daten neu. */
  aktualisieren(stand: VrRoomStand): void {
    const panel = stand.activeVrPanel;
    const planer = panel === 'planer';
    this.zeigen('wand', planer);
    this.zeigen('inbox', panel === 'inbox');
    this.zeigen('info', istInfo(panel));
    this.zeigen('werkzeug', planer || panel === 'inbox');
    this.zeigen('aktion', planer);
    const vorher = this.zuletzt;
    for (const rolle of ROLLEN) {
      if (!vorher || FELDER[rolle].some((feld) => stand[feld] !== vorher[feld])) this.zeichne(rolle, stand);
    }
    this.zuletzt = stand;
  }

  private anlegen(masse: readonly [number, number], anisotropie: number, innen: boolean): Anzeige {
    const f = flaeche(masse[0], masse[1]);
    const tex = textur(f, anisotropie);
    if (innen) {
      // Die Textur spiegelt ihr U, damit der Text von innen lesbar ist.
      tex.repeat.x = -1;
      tex.offset.x = 1;
    }
    const material = new THREE.MeshBasicMaterial({ map: tex, side: innen ? THREE.BackSide : THREE.FrontSide, toneMapped: false });
    return { f, tex, material };
  }

  private halten(rolle: TexturRolle, halter: THREE.Object3D, anzeige: Anzeige): void {
    this.halter.set(rolle, halter);
    this.anzeige.set(rolle, anzeige);
  }

  private zeigen(rolle: TexturRolle, sichtbar: boolean): void {
    const halter = this.halter.get(rolle);
    if (halter) halter.visible = sichtbar;
  }

  /** Flügel neben der Wand: Anzeige vor einem Schiefer-Rahmen, zum Nutzer gedreht. */
  private fluegel(rolle: Rolle, masse: readonly [number, number], x: number, winkelGrad: number, eltern: THREE.Group, anisotropie: number): void {
    const gruppe = new THREE.Group();
    gruppe.position.set(x, BOEGEN.wand.mitteY, -1.02);
    gruppe.rotation.y = THREE.MathUtils.degToRad(winkelGrad);
    const hoehe = (0.9 * masse[1]) / masse[0];
    const rahmen = new THREE.Mesh(
      new THREE.PlaneGeometry(0.924, hoehe + 0.024),
      new THREE.MeshStandardMaterial({ color: this.farben.surface, roughness: 0.5, metalness: 0.3 }),
    );
    rahmen.position.z = -0.004;
    gruppe.add(rahmen);
    const anzeige = this.anlegen(masse, anisotropie, false);
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(0.9, hoehe), anzeige.material);
    mesh.userData = { rolle };
    gruppe.add(mesh);
    eltern.add(gruppe);
    this.halten(rolle, gruppe, anzeige);
    this.pickbar.push(mesh);
  }

  private zeichne(rolle: TexturRolle, stand: VrRoomStand): void {
    const f = this.anzeige.get(rolle)?.f;
    if (!f) return;
    const { farben, schrift, heute } = this;
    switch (rolle) {
      case 'wand':
        zeichneWand(f, farben, schrift, stand, heute);
        break;
      case 'inbox':
        zeichneInbox(f, farben, schrift, stand);
        break;
      case 'info':
        zeichneInfo(f, farben, schrift, istInfo(stand.activeVrPanel) ? stand.activeVrPanel : 'auswertung', stand);
        break;
      case 'nav':
        zeichneNav(f, farben, schrift, stand.activeVrPanel);
        break;
      case 'werkzeug':
        zeichneWerkzeuge(f, farben, schrift, stand);
        break;
      case 'aktion':
        zeichneAktion(f, farben, schrift, stand);
        break;
      case 'lage':
        zeichneLage(f, farben, schrift, stand, heute);
        break;
      case 'stationen':
        zeichneStationenLeiste(f, farben, schrift, stand);
        break;
    }
    this.anzeige.get(rolle)!.tex.needsUpdate = true;
  }
}
