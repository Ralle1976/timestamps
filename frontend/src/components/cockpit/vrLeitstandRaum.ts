/**
 * Architektur des Leitstands: Bodenscheibe mit Ringlinien, die gekrümmte Konsole mit
 * Deckplatte und Akzentkante sowie die Rahmen der Anzeige-Bögen. Keine Box-Möbel und
 * keine dynamischen Punktlichter — das Licht kommt aus der Umgebung (IBL).
 */
import * as THREE from 'three';
import type { VrFarben } from './vrCanvasBasis';

const DEG = THREE.MathUtils.degToRad;

/** Maße in Metern, Nutzer im Ursprung, Blick nach −z; Bögen sind um −z zentriert. */
export const BOEGEN = {
  wand: { radius: 2.05, winkel: 70, mitteY: 1.75, hoehe: 1.2 },
  nav: { radius: 2.0, winkel: 70, mitteY: 1.015, hoehe: 0.2325 },
  werkzeug: { radius: 2.0, winkel: 70, mitteY: 2.5, hoehe: 0.2325 },
  konsole: { radius: 1.36, winkel: 100, von: 0.04, bis: 0.9 },
  deckplatte: { von: 0.98, bis: 1.36, y: 0.95, winkel: 100 },
} as const;

/** Waagerechter Zylinderbogen, von innen zu sehen (BackSide); `winkel` in Grad. */
export function bogen(radius: number, hoehe: number, winkel: number, material: THREE.Material, segmente = 96): THREE.Mesh {
  const oeffnung = DEG(winkel);
  const geometrie = new THREE.CylinderGeometry(radius, radius, hoehe, segmente, 1, true, Math.PI - oeffnung / 2, oeffnung);
  return new THREE.Mesh(geometrie, material);
}

/** Liegender Ring (ganz oder Bogen um −z). */
export function flachRing(von: number, bis: number, winkel: number, material: THREE.Material, segmente = 96): THREE.Mesh {
  const oeffnung = DEG(winkel);
  const ganz = winkel >= 360;
  const geometrie = new THREE.RingGeometry(von, bis, segmente, 1, ganz ? 0 : Math.PI / 2 - oeffnung / 2, ganz ? Math.PI * 2 : oeffnung);
  const mesh = new THREE.Mesh(geometrie, material);
  mesh.rotation.x = -Math.PI / 2;
  return mesh;
}

/** Shell, die in AR verschwindet (Boden und Ringlinien); Konsole und Flächen bleiben. */
export function baueBoden(farben: VrFarben): THREE.Group {
  const boden = new THREE.Group();
  const scheibe = new THREE.Mesh(
    new THREE.CircleGeometry(3.2, 96),
    new THREE.MeshStandardMaterial({ color: farben.canvas, roughness: 0.9, metalness: 0.05 }),
  );
  scheibe.rotation.x = -Math.PI / 2;
  boden.add(scheibe);
  const linienMaterial = new THREE.MeshBasicMaterial({ color: farben.border, transparent: true, opacity: 0.9, side: THREE.DoubleSide, toneMapped: false });
  for (const radius of [1.75, 2.35, 2.95]) {
    const linie = flachRing(radius - 0.004, radius + 0.004, 360, linienMaterial, 128);
    linie.position.y = 0.002;
    boden.add(linie);
  }
  return boden;
}

/** Konsole: Fußband, Deckplatte und die leuchtende Akzentkante an ihrem äußeren Rand. */
export function baueKonsole(farben: VrFarben): THREE.Group {
  const konsole = new THREE.Group();
  const { radius, winkel, von, bis } = BOEGEN.konsole;
  const schiefer = new THREE.MeshStandardMaterial({ color: farben.sunken, roughness: 0.5, metalness: 0.25, side: THREE.DoubleSide });
  const fuss = bogen(radius, bis - von, winkel, schiefer);
  fuss.position.y = (von + bis) / 2;
  konsole.add(fuss);

  const platte = flachRing(BOEGEN.deckplatte.von, BOEGEN.deckplatte.bis, BOEGEN.deckplatte.winkel, new THREE.MeshStandardMaterial({ color: farben.surface, roughness: 0.32, metalness: 0.4, side: THREE.DoubleSide }));
  platte.position.y = BOEGEN.deckplatte.y;
  konsole.add(platte);

  const kante = flachRing(radius - 0.012, radius, winkel, new THREE.MeshBasicMaterial({ color: farben.accent, side: THREE.DoubleSide, toneMapped: false }));
  kante.position.y = BOEGEN.deckplatte.y + 0.002;
  konsole.add(kante);
  return konsole;
}

/** Dunkler Rahmen knapp hinter den Anzeige-Bögen, damit die Flächen wie Glas vor Schiefer wirken. */
export function baueRahmen(farben: VrFarben): THREE.Group {
  const rahmen = new THREE.Group();
  const material = new THREE.MeshStandardMaterial({ color: farben.sunken, roughness: 0.6, metalness: 0.2, side: THREE.BackSide });
  for (const teil of [BOEGEN.wand, BOEGEN.nav, BOEGEN.werkzeug]) {
    const mesh = bogen(teil.radius + 0.012, teil.hoehe + 0.06, teil.winkel + 2, material);
    mesh.position.y = teil.mitteY;
    rahmen.add(mesh);
  }
  return rahmen;
}
