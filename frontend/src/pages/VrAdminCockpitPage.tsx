/**
 * VrAdminCockpitPage (Wave 8A.5)
 * WebXR VR & AR Admin-Schaltzentrale (/cockpit/vr) mit echten Live-KPIs,
 * Ressourcen-Radar, klickbaren 3D-Schnellportalen sowie originalen Sculta-3D-Modellen
 * (/models/sculta/*.glb). Desktop-Orbit-Steuerung als direkter Fallback ohne Brille.
 */
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { ArrowLeft, Eye, RefreshCw, RotateCcw } from 'lucide-react';
import { MainLayout } from '../layouts';
import { Button, ErrorBanner } from '../components/common';
import { VrHeadsetIcon } from '../components/planungstafel/ResourceIcons';
import {
  VR_QUICK_PORTALS,
  renderCenterKpiTexture,
  renderLeftRadarTexture,
  renderPortalTileTexture,
} from '../components/cockpit/vrCanvasPanels';
import { useCockpitKpi } from '../hooks';
import { getBoard, type BoardResponse } from '../services/planungstafelService';

const SCULTA_TABLE_MODELS = [
  { key: 'worker', label: 'Mitarbeiter', url: '/models/sculta/worker.glb', x: -0.78, scale: 0.42 },
  { key: 'crew', label: 'Kolonne', url: '/models/sculta/crew.glb', x: -0.39, scale: 0.42 },
  { key: 'vehicle', label: 'Fahrzeug', url: '/models/sculta/vehicle.glb', x: 0.0, scale: 0.34 },
  { key: 'machine', label: 'Maschine', url: '/models/sculta/machine.glb', x: 0.39, scale: 0.36 },
  { key: 'site', label: 'Baustelle', url: '/models/sculta/site.glb', x: 0.78, scale: 0.36 },
];

function todayIso(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

function addDaysIso(iso: string, days: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

export const VrAdminCockpitPage: React.FC = () => {
  const navigate = useNavigate();
  const mountRef = useRef<HTMLDivElement | null>(null);
  const { kpi, fehler, neuLaden } = useCockpitKpi();
  const [board, setBoard] = useState<BoardResponse | null>(null);
  const [vrSupported, setVrSupported] = useState(false);
  const [arSupported, setArSupported] = useState(false);
  const [xrMode, setXrMode] = useState<'desktop' | 'vr' | 'ar'>('desktop');
  const [xrError, setXrError] = useState<string | null>(null);
  const [activeHover, setActiveHover] = useState<string | null>(null);
  const [loadedModelsCount, setLoadedModelsCount] = useState(0);

  const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
  const sceneRef = useRef<THREE.Scene | null>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const controlsRef = useRef<OrbitControls | null>(null);
  const roomGroupRef = useRef<THREE.Group | null>(null);
  const xrSessionRef = useRef<XRSession | null>(null);

  const centerCanvas = useMemo(() => {
    const c = document.createElement('canvas');
    c.width = 1024;
    c.height = 512;
    return c;
  }, []);
  const radarCanvas = useMemo(() => {
    const c = document.createElement('canvas');
    c.width = 896;
    c.height = 512;
    return c;
  }, []);
  const centerMeshRef = useRef<THREE.Mesh | null>(null);
  const radarMeshRef = useRef<THREE.Mesh | null>(null);

  useEffect(() => {
    const von = todayIso();
    const bis = addDaysIso(von, 6);
    void getBoard(von, bis)
      .then(setBoard)
      .catch(() => {
        // Fehler im KPI-Banner transparent belassen
      });
  }, []);

  useEffect(() => {
    const xr = (navigator as Navigator & { xr?: XRSystem }).xr;
    if (!xr || typeof xr.isSessionSupported !== 'function') return;
    void xr.isSessionSupported('immersive-vr').then(setVrSupported).catch(() => {});
    void xr.isSessionSupported('immersive-ar').then(setArSupported).catch(() => {});
  }, []);

  // Three.js + WebXR Szene einmalig aufbauen
  useEffect(() => {
    const host = mountRef.current;
    if (!host) return;

    const width = Math.max(320, host.clientWidth || 960);
    const height = Math.max(420, host.clientHeight || 560);

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(width, height);
    renderer.xr.enabled = true;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    host.appendChild(renderer.domElement);
    rendererRef.current = renderer;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0b1120);
    sceneRef.current = scene;

    const camera = new THREE.PerspectiveCamera(62, width / height, 0.05, 40);
    camera.position.set(0, 1.56, 2.05);
    cameraRef.current = camera;

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.target.set(0, 1.34, -1.55);
    controls.enableDamping = true;
    controls.maxDistance = 5.5;
    controls.minDistance = 0.8;
    controls.update();
    controlsRef.current = controls;

    // Zero-Overhead Licht (kein PointLight-Cluster)
    scene.add(new THREE.HemisphereLight(0xe2e8f0, 0x1e293b, 1.15));
    const dirLight = new THREE.DirectionalLight(0xffffff, 1.1);
    dirLight.position.set(2.5, 4.5, 3.0);
    scene.add(dirLight);

    // Raum-Elemente (in AR ausgeblendet fuer Passthrough)
    const roomGroup = new THREE.Group();
    const grid = new THREE.GridHelper(12, 24, 0x334155, 0x1e293b);
    roomGroup.add(grid);
    const floor = new THREE.Mesh(
      new THREE.CircleGeometry(4.8, 48),
      new THREE.MeshStandardMaterial({ color: 0x0f172a, roughness: 0.9 })
    );
    floor.rotation.x = -Math.PI / 2;
    floor.position.y = -0.005;
    roomGroup.add(floor);
    scene.add(roomGroup);
    roomGroupRef.current = roomGroup;

    // 1. Zentrale KPI-Konsole
    const centerMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(2.0, 1.0),
      new THREE.MeshBasicMaterial({
        map: renderCenterKpiTexture(centerCanvas, null, null),
      })
    );
    centerMesh.position.set(0, 1.66, -2.05);
    scene.add(centerMesh);
    centerMeshRef.current = centerMesh;

    // 2. Linker Fluegel: Ressourcenradar
    const radarMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(1.62, 0.94),
      new THREE.MeshBasicMaterial({
        map: renderLeftRadarTexture(radarCanvas, null),
      })
    );
    radarMesh.position.set(-1.76, 1.6, -1.42);
    radarMesh.rotation.y = Math.PI / 5;
    scene.add(radarMesh);
    radarMeshRef.current = radarMesh;

    // 3. Rechter Fluegel: 6 interaktive 3D-Schnellportale
    const portalMeshes: THREE.Mesh[] = [];
    const portalGroup = new THREE.Group();
    portalGroup.position.set(1.76, 1.6, -1.42);
    portalGroup.rotation.y = -Math.PI / 5;

    VR_QUICK_PORTALS.forEach((p, idx) => {
      const col = idx % 2;
      const row = Math.floor(idx / 2);
      const tex = renderPortalTileTexture(p, false);
      const mesh = new THREE.Mesh(
        new THREE.PlaneGeometry(0.78, 0.29),
        new THREE.MeshBasicMaterial({ map: tex })
      );
      mesh.position.set(col === 0 ? -0.41 : 0.41, 0.34 - row * 0.34, 0);
      mesh.userData = { portal: p, hovered: false };
      portalGroup.add(mesh);
      portalMeshes.push(mesh);
    });
    scene.add(portalGroup);

    // 4. Taktischer Briefing-Tisch mit originalen Sculta-3D-Modellen
    const tableGroup = new THREE.Group();
    const tableTop = new THREE.Mesh(
      new THREE.BoxGeometry(2.15, 0.06, 0.85),
      new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.45, metalness: 0.3 })
    );
    tableTop.position.set(0, 0.86, -1.02);
    tableGroup.add(tableTop);
    const tableLeg = new THREE.Mesh(
      new THREE.CylinderGeometry(0.18, 0.24, 0.84, 24),
      new THREE.MeshStandardMaterial({ color: 0x0f172a, roughness: 0.6, metalness: 0.4 })
    );
    tableLeg.position.set(0, 0.42, -1.02);
    tableGroup.add(tableLeg);

    const scultaSpinners: THREE.Object3D[] = [];
    const loader = new GLTFLoader();
    let mounted = true;

    SCULTA_TABLE_MODELS.forEach((item) => {
      loader.load(
        item.url,
        (gltf) => {
          if (!mounted) return;
          const wrapper = new THREE.Group();
          const obj = gltf.scene;
          const rawBox = new THREE.Box3().setFromObject(obj);
          const rawSize = new THREE.Vector3();
          rawBox.getSize(rawSize);
          const maxDim = Math.max(0.01, rawSize.x, rawSize.y, rawSize.z);
          const normScale = 0.32 / maxDim;
          obj.scale.setScalar(normScale);
          // GLB-Assets sauber auf Tischoberkante ausrichten
          const box = new THREE.Box3().setFromObject(obj);
          const center = new THREE.Vector3();
          box.getCenter(center);
          obj.position.set(-center.x, -box.min.y, -center.z);
          wrapper.add(obj);
          wrapper.position.set(item.x, 0.89, -1.02);
          tableGroup.add(wrapper);
          scultaSpinners.push(wrapper);
          setLoadedModelsCount((n) => n + 1);
        },
        undefined,
        () => {
          // Falls einzelnes Asset fehlt, Block bleibt ohne Absturz
        }
      );
    });
    scene.add(tableGroup);

    // Raycaster fuer Desktop-Maus + VR-Controller
    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2();
    const tempMatrix = new THREE.Matrix4();

    const triggerPortal = (route: string) => {
      if (xrSessionRef.current) {
        void xrSessionRef.current.end().catch(() => {});
      }
      navigate(route);
    };

    const onPointerMove = (ev: PointerEvent) => {
      const rect = renderer.domElement.getBoundingClientRect();
      pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
      pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
      raycaster.setFromCamera(pointer, camera);
      const hits = raycaster.intersectObjects(portalMeshes, false);
      const hitMesh = hits[0]?.object as THREE.Mesh | undefined;
      renderer.domElement.style.cursor = hitMesh ? 'pointer' : 'grab';
      setActiveHover(hitMesh ? (hitMesh.userData.portal.id as string) : null);
    };

    let pointerDownX = 0;
    let pointerDownY = 0;
    const onPointerDown = (ev: PointerEvent) => {
      pointerDownX = ev.clientX;
      pointerDownY = ev.clientY;
    };

    const onClick = (ev: MouseEvent) => {
      if (Math.hypot(ev.clientX - pointerDownX, ev.clientY - pointerDownY) > 6) {
        return;
      }
      const rect = renderer.domElement.getBoundingClientRect();
      pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
      pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
      raycaster.setFromCamera(pointer, camera);
      const hits = raycaster.intersectObjects(portalMeshes, false);
      if (hits[0]) {
        const portal = hits[0].object.userData.portal as { route: string };
        triggerPortal(portal.route);
      }
    };

    // VR-Controller 0 & 1 Strahl + Select
    const laserGeom = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(0, 0, 0),
      new THREE.Vector3(0, 0, -4),
    ]);
    const laserMat = new THREE.LineBasicMaterial({ color: 0xf97316 });
    const controllers = [0, 1].map((idx) => {
      const ctrl = renderer.xr.getController(idx);
      ctrl.add(new THREE.Line(laserGeom, laserMat));
      ctrl.addEventListener('select', () => {
        tempMatrix.identity().extractRotation(ctrl.matrixWorld);
        raycaster.ray.origin.setFromMatrixPosition(ctrl.matrixWorld);
        raycaster.ray.direction.set(0, 0, -1).applyMatrix4(tempMatrix);
        const hits = raycaster.intersectObjects(portalMeshes, false);
        if (hits[0]) {
          const portal = hits[0].object.userData.portal as { route: string };
          triggerPortal(portal.route);
        }
      });
      scene.add(ctrl);
      return ctrl;
    });

    renderer.domElement.addEventListener('pointerdown', onPointerDown);
    renderer.domElement.addEventListener('pointermove', onPointerMove);
    renderer.domElement.addEventListener('click', onClick);

    const onResize = () => {
      const nw = Math.max(320, host.clientWidth || 960);
      const nh = Math.max(420, host.clientHeight || 560);
      camera.aspect = nw / nh;
      camera.updateProjectionMatrix();
      renderer.setSize(nw, nh);
    };
    window.addEventListener('resize', onResize);

    let lastT = performance.now();
    renderer.setAnimationLoop(() => {
      const now = performance.now();
      const dt = Math.min(0.05, (now - lastT) / 1000);
      lastT = now;
      for (const s of scultaSpinners) {
        s.rotation.y += dt * 0.35;
      }
      controls.update();
      renderer.render(scene, camera);
    });

    return () => {
      mounted = false;
      window.removeEventListener('resize', onResize);
      renderer.domElement.removeEventListener('pointerdown', onPointerDown);
      renderer.domElement.removeEventListener('pointermove', onPointerMove);
      renderer.domElement.removeEventListener('click', onClick);
      controllers.forEach((c) => scene.remove(c));
      renderer.setAnimationLoop(null);
      controls.dispose();
      renderer.dispose();
      if (renderer.domElement.parentNode === host) {
        host.removeChild(renderer.domElement);
      }
    };
  }, [centerCanvas, radarCanvas, navigate]);

  // Texturen nur bei echten Datenupdates neu zeichnen (0 Hz idle)
  useEffect(() => {
    const mesh = centerMeshRef.current;
    if (!mesh) return;
    const mat = mesh.material as THREE.MeshBasicMaterial;
    mat.map?.dispose();
    mat.map = renderCenterKpiTexture(centerCanvas, kpi, fehler);
    mat.needsUpdate = true;
  }, [kpi, fehler, centerCanvas]);

  useEffect(() => {
    const mesh = radarMeshRef.current;
    if (!mesh) return;
    const mat = mesh.material as THREE.MeshBasicMaterial;
    mat.map?.dispose();
    mat.map = renderLeftRadarTexture(radarCanvas, board);
    mat.needsUpdate = true;
  }, [board, radarCanvas]);

  const startXrSession = async (mode: 'immersive-vr' | 'immersive-ar') => {
    setXrError(null);
    const xr = (navigator as Navigator & { xr?: XRSystem }).xr;
    const renderer = rendererRef.current;
    const scene = sceneRef.current;
    const room = roomGroupRef.current;
    if (!xr || !renderer || !scene || !room) {
      setXrError('WebXR wird von diesem Browser/Gerät aktuell nicht bereitgestellt.');
      return;
    }
    try {
      const session = await xr.requestSession(mode, {
        optionalFeatures: ['local-floor', 'bounded-floor', 'hand-tracking'],
      });
      xrSessionRef.current = session;
      const isAr = mode === 'immersive-ar';
      setXrMode(isAr ? 'ar' : 'vr');
      scene.background = isAr ? null : new THREE.Color(0x0b1120);
      renderer.setClearAlpha(isAr ? 0 : 1);
      room.visible = !isAr;

      session.addEventListener('end', () => {
        xrSessionRef.current = null;
        setXrMode('desktop');
        scene.background = new THREE.Color(0x0b1120);
        renderer.setClearAlpha(1);
        room.visible = true;
      });
      await renderer.xr.setSession(session);
    } catch (err) {
      setXrError(
        err instanceof Error
          ? err.message
          : `Konnte ${mode} nicht starten — bitte Browser-/Headset-Berechtigung prüfen.`
      );
    }
  };

  const resetCamera = () => {
    if (cameraRef.current && controlsRef.current) {
      cameraRef.current.position.set(0, 1.56, 2.05);
      controlsRef.current.target.set(0, 1.34, -1.55);
      controlsRef.current.update();
    }
  };

  return (
    <MainLayout>
      <div className="space-y-4" data-testid="vr-admin-cockpit-page">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <Link
              to="/cockpit"
              className="inline-flex items-center gap-1 text-xs font-medium text-primary-700 hover:underline"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Zurück zum Verwaltungs-Cockpit
            </Link>
            <h1 className="mt-1 flex items-center gap-2 text-2xl font-bold tracking-tight text-ink">
              <VrHeadsetIcon className="h-6 w-6 text-primary-600" />
              <span>VR / AR Admin-Schaltzentrale (WebXR)</span>
            </h1>
            <p className="mt-0.5 text-sm text-ink-muted">
              Räumliche Kommandozentrale exklusiv für die Verwaltung: Live-KPIs, Ressourcenradar
              mit eigenen Sculta-3D-Modellen ({loadedModelsCount}/5 geladen) und 1-Klick-Sprung in
              Auswertungen.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              size="sm"
              variant="secondary"
              onClick={() => void neuLaden()}
            >
              <RefreshCw className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
              KPIs aktualisieren
            </Button>
            <Button size="sm" variant="secondary" onClick={resetCamera}>
              <RotateCcw className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
              Kamera zentrieren
            </Button>
            <Button
              size="sm"
              data-testid="enter-vr-btn"
              disabled={!vrSupported || xrMode !== 'desktop'}
              onClick={() => void startXrSession('immersive-vr')}
            >
              <VrHeadsetIcon className="mr-1.5 h-4 w-4" />
              {vrSupported ? 'In VR-Brille öffnen (WebXR)' : 'VR (Headset nicht erkannt)'}
            </Button>
            <Button
              size="sm"
              variant="secondary"
              data-testid="enter-ar-btn"
              disabled={!arSupported || xrMode !== 'desktop'}
              onClick={() => void startXrSession('immersive-ar')}
            >
              <Eye className="mr-1.5 h-4 w-4" aria-hidden="true" />
              {arSupported ? 'AR-Passthrough starten' : 'AR (Passthrough nicht erkannt)'}
            </Button>
          </div>
        </div>

        {(fehler || xrError) && <ErrorBanner message={fehler || xrError} />}

        {/* 3D / WebXR Canvas */}
        <div className="relative overflow-hidden rounded-xl border border-ink-border bg-[#0B1120] shadow-sm">
          <div
            ref={mountRef}
            data-testid="vr-cockpit-canvas-host"
            className="h-[520px] w-full"
          />
          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-800 bg-slate-950/90 px-4 py-2 text-xs text-slate-300">
            <span>
              Steuerung: Ziehen = Drehen · Mausrad = Zoom · Klick auf rechtes 3D-Portal (oder
              VR-Trigger) = Modul öffnen
              {activeHover ? ` · Ziel: ${activeHover}` : ''}
            </span>
            <span className="font-mono text-[11px] text-amber-300">
              Modus: {xrMode.toUpperCase()} · Sculta GLB: {loadedModelsCount}/5
            </span>
          </div>
        </div>

        {/* Direkte 2D-Schnellportale neben/unter der VR-Bühne (Barrierefreiheit) */}
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6">
          {VR_QUICK_PORTALS.map((portal) => (
            <Link
              key={portal.id}
              to={portal.route}
              className="rounded-lg border border-ink-border bg-surface p-3 text-xs transition-colors hover:border-primary-600 hover:bg-primary-50/40"
            >
              <div className="font-bold text-ink">{portal.label}</div>
              <div className="mt-0.5 text-[11px] text-ink-muted">{portal.sublabel}</div>
            </Link>
          ))}
        </div>
      </div>
    </MainLayout>
  );
};
