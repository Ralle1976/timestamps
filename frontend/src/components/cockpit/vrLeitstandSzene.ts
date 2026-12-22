/**
 * Die 3D-Szene des Leitstands (S-VR-Planer): Renderer, Kamera, Umgebung, Aufbau des
 * Raums, Render-on-demand (nur bei Änderung; in XR jeden Frame) und die XR-Session.
 * Die Session endet über den Raum-Controller — oder sofort, wenn die Szene während des Starts zerstört wird.
 */
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { schriftArt, vrStilLesen } from './vrCanvasBasis';
import { VrAnzeigen } from './vrLeitstandAnzeigen';
import { VrEingabe } from './vrLeitstandEingabe';
import { baueBoden, baueKonsole, baueRahmen } from './vrLeitstandRaum';
import type { StationKey } from './vrPanels';
import type { VrRoomController } from './vrRoomController';
import type { VrRoomStand } from './vrRoomTypen';
import { baueStationen, type StationObjekte } from './vrStations';
import type { VrZiel } from './vrTreffer';
import { zielAusfuehren } from './vrZielAktionen';

export type VrModus = 'immersive-vr' | 'immersive-ar';

export interface VrSzeneMeldungen {
  hover(text: string | null): void;
  modelle(anzahl: number): void;
  sessionZuende(): void;
  route(route: string): void;
}

interface Controller {
  objekt: THREE.Group;
  laser: THREE.Line;
  pose: THREE.Matrix4;
}

/**
 * Blickpunkt der Kamera, ihr Ausschnitt (halbe Höhe/Breite in Metern) und die Standard-Blickrichtung.
 * Die Breite reicht für die Flügel, deren äußere Punkte 0,44 m vor dem Blickpunkt liegen.
 */
const ZIEL = new THREE.Vector3(0, 1.6, -1.1);
const AUSSCHNITT_HOEHE = 1.12;
const AUSSCHNITT_BREITE = 2.15;
const BLICK = new THREE.Vector3(0, 0.12, 1).normalize();

export class VrLeitstandSzene {
  readonly renderer: THREE.WebGLRenderer;
  private readonly scene = new THREE.Scene();
  private readonly kamera: THREE.PerspectiveCamera;
  private readonly controls: OrbitControls;
  private readonly eingabe: VrEingabe;
  private readonly anzeigen: VrAnzeigen;
  private readonly stationen: Map<StationKey, StationObjekte>;
  private readonly controller: Controller[] = [];
  /** Boden und Ringlinien — in AR gehört der Boden nicht in den Passthrough. */
  private readonly schale = new THREE.Group();
  private readonly hintergrund: THREE.Color;
  private readonly umgebung: THREE.Texture;
  private readonly beobachter: ResizeObserver;
  private readonly richtung = new THREE.Vector3();
  private hoverText: string | null = null;
  private dirty = true;
  private zerstoert = false;

  constructor(
    private readonly host: HTMLElement,
    private readonly raum: VrRoomController,
    private readonly meldungen: VrSzeneMeldungen,
    heute: string,
  ) {
    const stil = vrStilLesen(host);
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
    this.renderer = renderer;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.xr.enabled = true;
    Object.assign(renderer.domElement.style, { display: 'block', width: '100%', height: '100%', touchAction: 'none' });
    host.appendChild(renderer.domElement);

    this.hintergrund = new THREE.Color(stil.farben.canvas);
    this.scene.background = this.hintergrund;
    // Licht kommt aus der Umgebung (IBL) plus einem schwachen Halbraumlicht — ohne Punktlichter.
    const pmrem = new THREE.PMREMGenerator(renderer);
    this.umgebung = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    pmrem.dispose();
    this.scene.environment = this.umgebung;
    this.scene.environmentIntensity = 0.8;
    this.scene.add(new THREE.HemisphereLight(stil.farben.text, stil.farben.canvas, 0.35));

    this.kamera = new THREE.PerspectiveCamera(58, 1, 0.05, 40);
    this.controls = new OrbitControls(this.kamera, renderer.domElement);
    this.controls.target.copy(ZIEL);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.12;
    this.controls.enablePan = false;
    this.controls.minDistance = 0.6;
    this.controls.maxDistance = 7;
    this.controls.minPolarAngle = THREE.MathUtils.degToRad(50);
    this.controls.maxPolarAngle = THREE.MathUtils.degToRad(95);
    this.controls.minAzimuthAngle = THREE.MathUtils.degToRad(-60);
    this.controls.maxAzimuthAngle = THREE.MathUtils.degToRad(60);
    // OrbitControls wendet das Mausrad im Event an und ruft dort selbst update() — der nächste Frame meldet „ruhig“.
    this.controls.addEventListener('change', this.beiWechsel);

    this.schale.add(baueBoden(stil.farben));
    this.scene.add(this.schale, baueKonsole(stil.farben), baueRahmen(stil.farben));
    const buehne = new THREE.Group();
    this.scene.add(buehne);
    // Modelle kommen asynchron: jeder Landung muss einen Render auslösen, sonst bleibt der Rahmen ohne Figur stehen.
    this.stationen = baueStationen(buehne, stil.farben, (n) => {
      meldungen.modelle(n);
      this.dirty = true;
    });
    this.anzeigen = new VrAnzeigen(buehne, stil.farben, schriftArt(stil), heute, renderer.capabilities.getMaxAnisotropy());
    this.eingabe = new VrEingabe(renderer.domElement, this.kamera, stil.farben, this.stationen, raum.stand);
    this.controllerAnlegen(stil.farben.accent);

    const dom = renderer.domElement;
    dom.addEventListener('pointermove', this.beiBewegung);
    dom.addEventListener('pointerleave', this.beiVerlassen);
    dom.addEventListener('pointerdown', this.beiDruck);
    dom.addEventListener('pointerup', this.beiLoslassen);
    this.beobachter = new ResizeObserver(() => this.messen());
    this.beobachter.observe(host);
    this.setStand(raum.stand);
    this.kameraZentrieren();
    this.messen();
    renderer.setAnimationLoop(this.render);
  }

  setStand(stand: VrRoomStand): void {
    this.anzeigen.aktualisieren(stand);
    this.eingabe.setzen(stand, this.anzeigen.pickbar);
    this.dirty = true;
  }

  /** Setzt Kamera und Orbit auf den Überblick zurück. */
  kameraZentrieren(): void {
    this.controls.target.copy(ZIEL);
    this.richtung.copy(BLICK);
    this.passen();
    this.dirty = true;
  }

  /** Läuft eine XR-Session, endet „VR verlassen“ im Raum; sonst führt der Weg zurück ins Cockpit. */
  get xrAktiv(): boolean {
    return this.renderer.xr.isPresenting;
  }

  /** Startet die XR-Session; in AR verschwindet der Boden, die Flächen bleiben im Raum. */
  async sessionStarten(modus: VrModus): Promise<void> {
    const xr = navigator.xr;
    if (!xr) throw new Error('WebXR wird von diesem Browser nicht unterstützt.');
    const session = await xr.requestSession(modus, { optionalFeatures: ['local-floor', 'bounded-floor', 'hand-tracking'] });
    // Während die Anfrage offen ist, kann der Leitstand verschwinden: ohne Renderer bliebe eine verwaiste Session im Headset.
    if (this.zerstoert) return session.end();
    this.renderer.xr.setReferenceSpaceType('local-floor');
    await this.renderer.xr.setSession(session);
    if (this.zerstoert) return session.end();
    this.raum.sessionSetzen(session);
    this.schale.visible = modus !== 'immersive-ar';
    if (modus === 'immersive-ar') {
      this.scene.background = null;
      this.renderer.setClearAlpha(0);
    }
    session.addEventListener('end', this.beiSessionEnde);
    this.dirty = true;
  }

  zerstoeren(): void {
    this.zerstoert = true;
    const { renderer } = this;
    renderer.setAnimationLoop(null);
    this.beobachter.disconnect();
    this.controls.dispose();
    const dom = renderer.domElement;
    dom.removeEventListener('pointermove', this.beiBewegung);
    dom.removeEventListener('pointerleave', this.beiVerlassen);
    dom.removeEventListener('pointerdown', this.beiDruck);
    dom.removeEventListener('pointerup', this.beiLoslassen);
    void this.raum.vrVerlassen();
    this.scene.traverse((objekt) => {
      const mesh = objekt as THREE.Mesh;
      if (!mesh.isMesh && !(objekt as THREE.Line).isLine) return;
      mesh.geometry.dispose();
      const material = mesh.material as THREE.Material | THREE.Material[];
      for (const m of Array.isArray(material) ? material : [material]) {
        if ('map' in m && m.map instanceof THREE.Texture) m.map.dispose();
        m.dispose();
      }
    });
    this.umgebung.dispose();
    renderer.dispose();
    dom.remove();
  }

  private controllerAnlegen(accent: string): void {
    const geometrie = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, 0, 0), new THREE.Vector3(0, 0, -1)]);
    for (let i = 0; i < 2; i++) {
      const objekt = this.renderer.xr.getController(i);
      const laser = new THREE.Line(geometrie, new THREE.LineBasicMaterial({ color: accent, transparent: true, opacity: 0.6, toneMapped: false }));
      laser.scale.z = 4;
      laser.visible = false;
      objekt.add(laser);
      objekt.addEventListener('connected', () => {
        laser.visible = true;
      });
      objekt.addEventListener('disconnected', () => {
        laser.visible = false;
      });
      objekt.addEventListener('select', () => this.waehlen(this.eingabe.controllerZiel(objekt)));
      this.controller.push({ objekt, laser, pose: new THREE.Matrix4() });
      this.scene.add(objekt);
    }
  }

  /** Setzt ein Ziel um — dieselbe Aktion für Maus, Touch und Controller-Laser. */
  private waehlen(ziel: VrZiel | null): void {
    if (!ziel) return;
    void zielAusfuehren(this.raum, ziel, { route: this.meldungen.route, xrAktiv: this.xrAktiv });
  }

  private hover(ziel: VrZiel | null): void {
    const text = this.eingabe.hoverSetzen(ziel);
    this.renderer.domElement.style.cursor = ziel ? 'pointer' : 'grab';
    if (text === this.hoverText) return;
    this.hoverText = text;
    this.meldungen.hover(text);
    this.dirty = true;
  }

  /** Hält die Blickrichtung und setzt den Abstand, mit dem der Ausschnitt vollständig ins Bild passt. */
  private passen(): void {
    const v = Math.tan(THREE.MathUtils.degToRad(this.kamera.fov / 2));
    const abstand = THREE.MathUtils.clamp(Math.max(AUSSCHNITT_HOEHE / v, AUSSCHNITT_BREITE / (v * this.kamera.aspect)), 1.2, 6);
    this.richtung.normalize();
    this.kamera.position.copy(this.controls.target).addScaledVector(this.richtung, abstand);
    this.controls.update();
  }

  private messen(): void {
    const breite = this.host.clientWidth;
    const hoehe = this.host.clientHeight;
    if (!breite || !hoehe) return;
    this.renderer.setSize(breite, hoehe, false);
    this.kamera.aspect = breite / hoehe;
    this.kamera.fov = this.kamera.aspect < 0.8 ? 74 : 58;
    this.kamera.updateProjectionMatrix();
    this.richtung.subVectors(this.kamera.position, this.controls.target);
    this.passen();
    this.dirty = true;
  }

  private readonly beiBewegung = (event: PointerEvent): void => this.hover(this.eingabe.mausZiel(event));
  private readonly beiVerlassen = (): void => this.hover(null);
  private readonly beiDruck = (event: PointerEvent): void => this.eingabe.druckMerken(event);
  private readonly beiLoslassen = (event: PointerEvent): void => {
    if (this.eingabe.istKlick(event)) this.waehlen(this.eingabe.mausZiel(event));
  };
  private readonly beiSessionEnde = (): void => {
    this.raum.sessionSetzen(null);
    this.schale.visible = true;
    this.scene.background = this.hintergrund;
    this.renderer.setClearAlpha(1);
    this.meldungen.sessionZuende();
    this.dirty = true;
  };
  private readonly beiWechsel = (): void => {
    this.dirty = true;
  };
  private readonly render = (): void => {
    this.controls.update();
    if (this.renderer.xr.isPresenting) {
      for (const c of this.controller) {
        // Erst wenn die Hand sich bewegt, gibt es einen Raycast — ruhige Hand kostet nichts.
        if (c.laser.visible && !c.pose.equals(c.objekt.matrixWorld)) {
          c.pose.copy(c.objekt.matrixWorld);
          this.hover(this.eingabe.controllerZiel(c.objekt));
        }
      }
      this.renderer.render(this.scene, this.kamera);
      return;
    }
    if (this.dirty) {
      this.renderer.render(this.scene, this.kamera);
      this.dirty = false;
    }
  };
}
