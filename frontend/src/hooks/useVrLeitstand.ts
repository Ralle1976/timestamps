/**
 * Bindet den VR-Leitstand an React: Szene am Mount-Host, Controller-Stand als State,
 * KPI und API-Keys (erst beim Öffnen des Panels), XR-Start und die Wege in die 2D-Module.
 */
import { useCallback, useEffect, useMemo, useRef, useState, type RefObject } from 'react';
import { useNavigate } from 'react-router-dom';
import { isoDatum } from '../components/cockpit/vrKalender';
import { VrLeitstandSzene, type VrModus } from '../components/cockpit/vrLeitstandSzene';
import { VrRoomController } from '../components/cockpit/vrRoomController';
import type { VrRoomStand } from '../components/cockpit/vrRoomTypen';
import { zielAusfuehren } from '../components/cockpit/vrZielAktionen';
import { getErrorMessage } from '../services/api';
import { getApiKeys } from '../services/integrationService';
import { useCockpitKpi } from './useCockpitKpi';

export type VrModusAnzeige = 'desktop' | VrModus;

/** Grober Zeiger (Finger, Stift): die Statuszeile nennt dann die Touch-Bewegungen statt Mausrad. */
function groberZeiger(): boolean {
  return window.matchMedia('(pointer: coarse)').matches;
}

async function unterstuetzt(modus: VrModus): Promise<boolean> {
  try {
    return (await navigator.xr?.isSessionSupported(modus)) ?? false;
  } catch {
    // Ohne Erlaubnis (z. B. nicht-secure origin) meldet der Browser einen Fehler statt „nein".
    return false;
  }
}

export function useVrLeitstand(mountRef: RefObject<HTMLDivElement>) {
  const navigate = useNavigate();
  const raum = useMemo(() => new VrRoomController(), []);
  const { kpi, fehler: kpiFehler, neuLaden } = useCockpitKpi();
  const szene = useRef<VrLeitstandSzene | null>(null);
  const apiGeladen = useRef(false);
  const [stand, setStand] = useState<VrRoomStand>(raum.stand);
  const [hover, setHover] = useState<string | null>(null);
  const [modelle, setModelle] = useState(0);
  const [modus, setModus] = useState<VrModusAnzeige>('desktop');
  const [fehler, setFehler] = useState<string | null>(null);
  const [verfuegbar, setVerfuegbar] = useState<Record<VrModus, boolean>>({ 'immersive-vr': false, 'immersive-ar': false });
  const [touch, setTouch] = useState(groberZeiger);

  useEffect(() => {
    const frage = window.matchMedia('(pointer: coarse)');
    const melden = (): void => setTouch(frage.matches);
    frage.addEventListener('change', melden);
    return () => frage.removeEventListener('change', melden);
  }, []);

  useEffect(() => {
    const host = mountRef.current;
    if (!host) return;
    const szeneAmHost = new VrLeitstandSzene(
      host,
      raum,
      { hover: setHover, modelle: setModelle, sessionZuende: () => setModus('desktop'), route: (route) => navigate(route) },
      isoDatum(new Date()),
    );
    szene.current = szeneAmHost;
    const abmelden = raum.subscribe((s) => {
      setStand(s);
      szeneAmHost.setStand(s);
    });
    void raum.boardLaden();
    void Promise.all([unterstuetzt('immersive-vr'), unterstuetzt('immersive-ar')]).then(([vr, ar]) => {
      setVerfuegbar({ 'immersive-vr': vr, 'immersive-ar': ar });
    });
    return () => {
      abmelden();
      szene.current = null;
      szeneAmHost.zerstoeren();
    };
    // navigate ändert seine Identität beim Routenwechsel; die Szene bleibt bis zum Unmount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [raum, mountRef]);

  useEffect(() => {
    raum.setKpi(kpi, kpiFehler);
  }, [raum, kpi, kpiFehler]);

  const integrationenOffen = stand.activeVrPanel === 'integrationen';
  useEffect(() => {
    if (!integrationenOffen || apiGeladen.current) return;
    apiGeladen.current = true;
    getApiKeys()
      .then((keys) => raum.setApiKeys(keys))
      .catch((err: unknown) => raum.setApiKeys([], getErrorMessage(err)));
  }, [integrationenOffen, raum]);

  const sessionStarten = useCallback(async (modusXr: VrModus) => {
    setFehler(null);
    try {
      await szene.current?.sessionStarten(modusXr);
      setModus(modusXr);
    } catch (err) {
      setFehler(getErrorMessage(err));
    }
  }, []);

  const in2dOeffnen = useCallback(async () => {
    try {
      navigate(await raum.in2dOeffnen());
    } catch (err) {
      setFehler(getErrorMessage(err));
    }
  }, [raum, navigate]);

  // Derselbe Weg wie die Fläche im Raum: mit Session endet sie, ohne Session geht es zurück ins Cockpit.
  const vrVerlassen = useCallback(async () => {
    try {
      await zielAusfuehren(raum, { art: 'nav', aktion: { kind: 'leave-vr' } }, { route: navigate, xrAktiv: szene.current?.xrAktiv ?? false });
    } catch (err) {
      setFehler(getErrorMessage(err));
    }
  }, [raum, navigate]);

  return {
    stand,
    raum,
    hover,
    modelle,
    modus,
    fehler,
    verfuegbar,
    neuLaden,
    sessionStarten,
    in2dOeffnen,
    vrVerlassen,
    kameraZentrieren: () => szene.current?.kameraZentrieren(),
    touch,
  };
}
