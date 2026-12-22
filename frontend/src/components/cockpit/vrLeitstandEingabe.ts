/**
 * Eingabe des Leitstands (S-VR-Planer): Maus und Touch auf der Bühne sowie der
 * Controller-Laser landen im selben Raycast — Treffer-Rolle + UV → zielFuerTreffer.
 * Hover zeigt Statuszeile und Stationsring; ein Klick ist ein pointerup ohne Ziehen.
 * Raycaster und Vektoren werden wiederverwendet, nichts wird je Bewegung neu angelegt.
 */
import * as THREE from 'three';
import type { VrFarben } from './vrCanvasBasis';
import type { StationKey } from './vrPanels';
import type { VrRoomStand } from './vrRoomTypen';
import { ringSetzen, type StationObjekte } from './vrStations';
import { zielFuerTreffer, zielLabel, type Rolle, type VrZiel } from './vrTreffer';
import { stationFuerObjekt } from './vrWallLayout';

/** Bewegung in CSS-Pixeln, bis zu der ein pointerup noch als Klick gilt (Orbit = Ziehen). */
const ZIEH_SCHWELLE = 6;

function sichtbar(objekt: THREE.Object3D): boolean {
  for (let o: THREE.Object3D | null = objekt; o; o = o.parent) if (!o.visible) return false;
  return true;
}

export class VrEingabe {
  private readonly raycaster = new THREE.Raycaster();
  private readonly zeiger = new THREE.Vector2();
  private readonly pose = new THREE.Matrix4();
  private readonly stationen: Map<StationKey, StationObjekte>;
  private readonly gruppen: THREE.Object3D[];
  private pickbar: THREE.Object3D[] = [];
  private stand: VrRoomStand;
  private hover: VrZiel | null = null;
  private druck: { x: number; y: number } | null = null;

  constructor(
    private readonly dom: HTMLElement,
    private readonly kamera: THREE.Camera,
    private readonly farben: VrFarben,
    stationen: Map<StationKey, StationObjekte>,
    stand: VrRoomStand,
  ) {
    this.stationen = stationen;
    this.gruppen = [...stationen.values()].map((s) => s.gruppe);
    this.stand = stand;
  }

  /** Nach jedem Stand: nur sichtbare Flächen sind treffbar, die Ringe folgen dem Fokus. */
  setzen(stand: VrRoomStand, pickbar: readonly THREE.Object3D[]): void {
    this.stand = stand;
    this.pickbar = [...pickbar.filter(sichtbar), ...this.gruppen];
    this.ringe();
  }

  mausZiel(event: PointerEvent): VrZiel | null {
    const r = this.dom.getBoundingClientRect();
    this.zeiger.set(((event.clientX - r.left) / r.width) * 2 - 1, -((event.clientY - r.top) / r.height) * 2 + 1);
    this.raycaster.setFromCamera(this.zeiger, this.kamera);
    return this.treffer();
  }

  /** Ziel entlang des Controller-Lasers (target-ray space, −z ist die Zeigerichtung). */
  controllerZiel(controller: THREE.Object3D): VrZiel | null {
    this.pose.identity().extractRotation(controller.matrixWorld);
    this.raycaster.ray.origin.setFromMatrixPosition(controller.matrixWorld);
    this.raycaster.ray.direction.set(0, 0, -1).applyMatrix4(this.pose);
    return this.treffer();
  }

  /** Setzt den Hover-Zustand und liefert den Text für die Statuszeile (null = kein Ziel). */
  hoverSetzen(ziel: VrZiel | null): string | null {
    this.hover = ziel;
    this.ringe();
    return ziel ? zielLabel(ziel, this.stand) : null;
  }

  druckMerken(event: PointerEvent): void {
    this.druck = { x: event.clientX, y: event.clientY };
  }

  istKlick(event: PointerEvent): boolean {
    const druck = this.druck;
    this.druck = null;
    return !!druck && Math.hypot(event.clientX - druck.x, event.clientY - druck.y) < ZIEH_SCHWELLE;
  }

  private treffer(): VrZiel | null {
    const [erste] = this.raycaster.intersectObjects(this.pickbar, true);
    if (!erste) return null;
    const rolle = erste.object.userData.rolle as Rolle | undefined;
    if (!rolle) {
      const station = stationFuerObjekt(erste.object);
      return station ? zielFuerTreffer(null, { x: 0, y: 0 }, station, this.stand) : null;
    }
    if (!erste.uv) return null;
    // Bogen-Flächen werden von innen gesehen: ihre U-Koordinate läuft spiegelt.
    const uv = erste.object.userData.gespiegelt ? { x: 1 - erste.uv.x, y: erste.uv.y } : erste.uv;
    return zielFuerTreffer(rolle, uv, null, this.stand);
  }

  private ringe(): void {
    const fokus = this.stand.fokus?.station ?? null;
    const hover = this.hover?.art === 'station' ? this.hover.station : null;
    for (const [key, station] of this.stationen) {
      ringSetzen(station, this.farben, key === fokus ? 'fokus' : key === hover ? 'hover' : 'ruhe');
    }
  }
}
