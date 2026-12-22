import { describe, expect, it } from 'vitest';
import { PerspectiveCamera, Group, Mesh, MeshBasicMaterial, SphereGeometry, Vector2, Vector3, Raycaster } from 'three';
import {
  AKTIONS_ZONEN,
  INBOX,
  INBOX_EINTRAEGE,
  SLOT_REIHENFOLGE,
  VR_NAV_STRIP,
  VR_TOOL_STRIP,
  WAND,
  ZEILEN_JE_WAND,
  aktionsZoneAt,
  inboxEintragAt,
  navAktionAt,
  stationFuerObjekt,
  toolAktionAt,
  wandZelleAt,
} from '../vrWallLayout';
import { VR_STATIONS } from '../vrPanels';

const TAGE = ['2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13'];
const ZEILEN = Array.from({ length: ZEILEN_JE_WAND }, (_, i) => `z${i}`);

describe('vrWallLayout', () => {
  it('ein UV-Punkt auf der Wand löst genau die gezeichnete Zelle auf', () => {
    const zeilenHoehe = (WAND.fussVon - WAND.kopfBis) / ZEILEN_JE_WAND;
    // Zeile 4, Tagesspalte 1 (Dienstag), Schicht-Unterzeile 3 (Nacht) — je die Mitte der Zelle
    const uv = {
      x: WAND.name + (1.5 / 7) * (1 - WAND.name),
      y: 1 - (WAND.kopfBis + (4 + 3.5 / SLOT_REIHENFOLGE.length) * zeilenHoehe),
    };
    expect(wandZelleAt(uv, TAGE, ZEILEN)).toEqual({ zeileId: 'z4', datum: '2026-12-08', slot: 'nacht' });
    expect(SLOT_REIHENFOLGE).toEqual(['tag', 'frueh', 'spaet', 'nacht']);
  });

  it('Kopfzeile, Fußzeile, Namensspalte und fehlende Zeilen treffen keine Zelle', () => {
    expect(wandZelleAt({ x: 0.5, y: 1 - 0.1 }, TAGE, ZEILEN)).toBeNull();
    expect(wandZelleAt({ x: 0.5, y: 0.01 }, TAGE, ZEILEN)).toBeNull();
    expect(wandZelleAt({ x: 0.1, y: 0.5 }, TAGE, ZEILEN)).toBeNull();
    expect(wandZelleAt({ x: 0.5, y: 1 - 0.9 }, TAGE, ZEILEN.slice(0, 3))).toBeNull();
  });

  it('Nav-Streifen: acht Felder in fester Reihenfolge, Treffer über die Breite', () => {
    expect(VR_NAV_STRIP).toHaveLength(8);
    expect(VR_NAV_STRIP.slice(0, 6).flatMap((p) => (p.kind === 'panel' ? [p.id] : []))).toEqual([
      'planer', 'inbox', 'auswertung', 'audit', 'integrationen', 'hilfe',
    ]);
    VR_NAV_STRIP.forEach((aktion, i) => {
      expect(navAktionAt({ x: (i + 0.5) / 8, y: 0.5 })).toEqual(aktion);
    });
    expect(VR_NAV_STRIP[6]).toEqual({ kind: 'open-2d' });
    expect(VR_NAV_STRIP[7]).toEqual({ kind: 'leave-vr' });
    expect(navAktionAt({ x: 0.5, y: 0.5 })).toEqual({ kind: 'panel', id: 'integrationen' });
  });

  it('Werkzeug-Streifen: Woche, Konflikte und Zeilen liegen nebeneinander', () => {
    const breite = 1 / VR_TOOL_STRIP.length;
    const aktionen = VR_TOOL_STRIP.map((_, i) => toolAktionAt({ x: (i + 0.5) * breite, y: 0.5 }));
    expect(aktionen).toEqual([
      'woche-zurueck', 'woche-vor', 'nur-konflikte', 'zeilen-zurueck', 'zeilen-vor',
    ]);
    expect(toolAktionAt({ x: 0.999, y: 0.1 })).toBe('zeilen-vor');
  });

  it('Aktionspanel: jede Zone trifft sich selbst und überdeckt keine andere', () => {
    for (const zone of AKTIONS_ZONEN) {
      const uv = { x: zone.x + zone.w / 2, y: 1 - (zone.y + zone.h / 2) };
      expect(aktionsZoneAt(uv)).toBe(zone.id);
    }
    for (const a of AKTIONS_ZONEN) {
      for (const b of AKTIONS_ZONEN) {
        if (a === b) continue;
        const ueberlapptX = a.x < b.x + b.w && b.x < a.x + a.w;
        const ueberlapptY = a.y < b.y + b.h && b.y < a.y + a.h;
        expect([a.id, b.id, ueberlapptX && ueberlapptY]).toEqual([a.id, b.id, false]);
      }
    }
    expect(aktionsZoneAt({ x: 0.5, y: 1 - 0.1 })).toBeNull();
  });

  it('Konflikt-Inbox: Einträge liegen unter dem Kopf, danach kommt nichts', () => {
    const reihenHoehe = (INBOX.fussVon - INBOX.kopfBis) / INBOX_EINTRAEGE;
    const mitte = (i: number) => 1 - (INBOX.kopfBis + (i + 0.5) * reihenHoehe);
    expect(inboxEintragAt({ x: 0.5, y: 1 - 0.1 }, 5)).toBeNull();
    expect(inboxEintragAt({ x: 0.5, y: mitte(0) }, 5)).toBe(0);
    expect(inboxEintragAt({ x: 0.5, y: mitte(3) }, 5)).toBe(3);
    expect(inboxEintragAt({ x: 0.5, y: mitte(3) }, 2)).toBeNull();
  });

  it('stationFuerObjekt läuft bis zum Träger mit der Station, sonst null', () => {
    const traeger = new Group();
    traeger.userData.station = 'machine';
    const kind = new Group();
    const mesh = new Mesh(new SphereGeometry(0.1), new MeshBasicMaterial());
    kind.add(mesh);
    traeger.add(kind);
    expect(stationFuerObjekt(mesh)).toBe('machine');
    expect(stationFuerObjekt(new Group())).toBeNull();
  });
});

describe('Station-Raycasting (echter three-Raycaster)', () => {
  const raycaster = new Raycaster();
  const origin = new Vector3(0, 1.5, 0.6);
  const blickAuf = (ziel: Vector3) => {
    const camera = new PerspectiveCamera(62, 1, 0.01, 50);
    camera.position.copy(origin);
    camera.lookAt(ziel);
    camera.updateMatrixWorld();
    return camera;
  };

  it.each(VR_STATIONS.map((s) => [s.key, s] as const))(
    'die Sculta-Gruppe „%s" wird getroffen und auf ihre Station aufgelöst',
    (_key, station) => {
      const traeger = new Group();
      traeger.userData.station = station.key;
      const modell = new Mesh(new SphereGeometry(0.16), new MeshBasicMaterial());
      modell.position.set(0, 0.16, 0);
      traeger.add(modell);
      const ziel = new Vector3(1.2, 0.93, -1.2);
      traeger.position.copy(ziel);
      traeger.updateMatrixWorld(true);

      raycaster.setFromCamera(new Vector2(0, 0), blickAuf(modell.getWorldPosition(new Vector3())));
      const treffer = raycaster.intersectObjects([traeger], true);
      expect(treffer).toHaveLength(1);
      expect(stationFuerObjekt(treffer[0].object)).toBe(station.key);
    },
  );

  it('ohne Gruppe in der Schusslinie gibt es keinen Treffer', () => {
    const ziel = new Vector3(1.2, 0.93, -1.2);
    const leereGruppe = new Group();
    leereGruppe.position.copy(ziel);
    raycaster.setFromCamera(new Vector2(0, 0), blickAuf(ziel));
    expect(raycaster.intersectObjects([leereGruppe], true)).toHaveLength(0);
  });
});
