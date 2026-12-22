/**
 * Die fünf Sculta-Stationen (S-VR-Planer): Modelle auf der Konsole, auf eine gemeinsame
 * Höhe normiert, mit Status-Ring. Jede Gruppe trägt userData.station — vom getroffenen
 * Mesh läuft stationFuerObjekt() zur Station.
 */
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import type { VrFarben } from './vrCanvasBasis';
import { VR_STATIONS, type StationKey } from './vrPanels';

export const STATION_RADIUS = 1.18;
export const STATION_Y = 0.95;
const MODELL_HOEHE = 0.24;
/** Podest unter dem Modell — hebt die Figur über den Beschriftungsstreifen vor der Station. */
const PODEST_HOEHE = 0.06;
const PODEST_RADIUS = 0.104;

export interface StationObjekte {
  gruppe: THREE.Group;
  ring: THREE.Mesh<THREE.RingGeometry, THREE.MeshBasicMaterial>;
}

export type RingZustand = 'fokus' | 'hover' | 'ruhe';

/** Der Ring zeigt Blick und Fokus — als Form (Dichte) und Farbe. */
export function ringSetzen(station: StationObjekte | undefined, farben: VrFarben, zustand: RingZustand): void {
  if (!station) return;
  const material = station.ring.material;
  material.color.set(zustand === 'fokus' ? farben.accent : zustand === 'hover' ? farben.accentText : farben.borderStrong);
  material.opacity = zustand === 'ruhe' ? 0.45 : 1;
}

export function baueStationen(
  eltern: THREE.Group,
  farben: VrFarben,
  onGeladen: (anzahl: number) => void,
): Map<StationKey, StationObjekte> {
  const loader = new GLTFLoader();
  const ringGeometrie = new THREE.RingGeometry(0.1, 0.124, 48);
  const ringMaterial = new THREE.MeshBasicMaterial({
    color: farben.borderStrong,
    transparent: true,
    opacity: 0.45,
    toneMapped: false,
    side: THREE.DoubleSide,
  });
  const podestGeometrie = new THREE.CylinderGeometry(PODEST_RADIUS, PODEST_RADIUS, PODEST_HOEHE, 48);
  const podestMaterial = new THREE.MeshStandardMaterial({ color: farben.sunken, roughness: 0.35, metalness: 0.5 });
  let geladen = 0;
  const stationen = new Map<StationKey, StationObjekte>();
  for (const station of VR_STATIONS) {
    const winkel = THREE.MathUtils.degToRad(station.winkel);
    const gruppe = new THREE.Group();
    gruppe.userData.station = station.key;
    gruppe.position.set(STATION_RADIUS * Math.sin(winkel), STATION_Y, -STATION_RADIUS * Math.cos(winkel));
    const podest = new THREE.Mesh(podestGeometrie, podestMaterial);
    podest.position.y = PODEST_HOEHE / 2;
    gruppe.add(podest);
    const ring = new THREE.Mesh(ringGeometrie, ringMaterial.clone());
    ring.rotation.x = -Math.PI / 2;
    ring.position.y = 0.004;
    gruppe.add(ring);
    eltern.add(gruppe);
    stationen.set(station.key, { gruppe, ring });
    loader.load(
      station.url,
      (gltf) => {
        const obj = gltf.scene;
        const roh = new THREE.Box3().setFromObject(obj);
        const groesse = new THREE.Vector3();
        roh.getSize(groesse);
        obj.scale.setScalar(MODELL_HOEHE / Math.max(0.01, groesse.x, groesse.y, groesse.z));
        const box = new THREE.Box3().setFromObject(obj);
        const mitte = new THREE.Vector3();
        box.getCenter(mitte);
        obj.position.set(-mitte.x, PODEST_HOEHE - box.min.y, -mitte.z);
        gruppe.add(obj);
        onGeladen(++geladen);
      },
      undefined,
      () => {
        // Fehlt ein Asset, bleibt die Station über Ring, Podest und Streifenfeld bedienbar.
      },
    );
  }
  return stationen;
}
