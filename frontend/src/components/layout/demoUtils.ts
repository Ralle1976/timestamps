import { useEffect, useState } from 'react';
import { fetchDemoStatus, type DemoRolle, type DemoStatus } from '../../services/authService';

export const WIKI_HANDBOOK_URL = 'https://github.com/Ralle1976/timestamps/wiki';
export const DEMO_TOUR_EVENT = 'timestamps:start-demo-tour';
export const DEMO_TOUR_DISMISS_EVENT = 'timestamps:dismiss-demo-tour';
export const DEMO_SCENARIO_EVENT = 'timestamps:open-scenario-guide';

let cachedDemoMode: boolean | null =
  import.meta.env.VITE_DEMO_MODE === 'true' ? true : null;
let inFlightDemoStatus: Promise<DemoStatus> | null = null;

export function fetchDemoStatusDeduped(): Promise<DemoStatus> {
  if (!inFlightDemoStatus) {
    inFlightDemoStatus = fetchDemoStatus().finally(() => {
      inFlightDemoStatus = null;
    });
  }
  return inFlightDemoStatus;
}

export function getCachedDemoMode(): boolean | null {
  return cachedDemoMode;
}

export function setCachedDemoMode(val: boolean): void {
  cachedDemoMode = val;
}

export function needsDemoRoleSwitch(
  user: { rolle?: string; erfassungsmodus?: string } | null | undefined,
  canStampTime: boolean,
  targetRolle: DemoRolle
): boolean {
  if (!user) return true;
  if (targetRolle === 'admin') return user.rolle !== 'admin';
  if (targetRolle === 'kolonnenfuehrer' || targetRolle === 'kolonnenfuehrer_multi') {
    return user.rolle !== 'kolonnenführer' && user.rolle !== 'admin';
  }
  if (targetRolle === 'mitarbeiter') {
    return !canStampTime || user.rolle !== 'mitarbeiter' || user.erfassungsmodus === 'auftragsbezogen';
  }
  if (targetRolle === 'mitarbeiter_auftrag') {
    return !canStampTime || user.rolle !== 'mitarbeiter' || user.erfassungsmodus !== 'auftragsbezogen';
  }
  return false;
}

export function useIsDemoMode(): boolean {
  const [demoMode, setDemoMode] = useState<boolean>(cachedDemoMode === true);
  useEffect(() => {
    let active = true;
    void fetchDemoStatusDeduped().then((res) => {
      if (!active) return;
      cachedDemoMode = res.demo_mode;
      setDemoMode(Boolean(res.demo_mode));
    });
    return () => {
      active = false;
    };
  }, []);
  return demoMode;
}
