import { useEffect, useState } from 'react';
import { fetchDemoStatus, type DemoRolle, type DemoStatus } from '../../services/authService';
import { darfStempeln, startrouteFor } from '../../types';

export const WIKI_HANDBOOK_URL = 'https://github.com/Ralle1976/timestamps/wiki';
export const DEMO_TOUR_EVENT = 'timestamps:start-demo-tour';
export const DEMO_TOUR_DISMISS_EVENT = 'timestamps:dismiss-demo-tour';
export const DEMO_SCENARIO_EVENT = 'timestamps:open-scenario-guide';

let cachedDemoMode: boolean | null =
  import.meta.env.VITE_DEMO_MODE === 'true' ? true : null;
let cachedSharedTenantName: string | null = null;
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

export function setCachedDemoMode(val: boolean | null): void {
  cachedDemoMode = val;
}

export function getCachedSharedTenantName(): string | null {
  return cachedSharedTenantName;
}

export function setCachedSharedTenantName(val?: string | null): void {
  cachedSharedTenantName = val ? val : null;
}

/** Mandantenname für den Demo-Schnellstart; in der privaten Sandbox keiner, wie im DemoBanner. */
export function demoTenantName(
  status: Pick<DemoStatus, 'sandbox_active' | 'shared_tenant_name'>
): string | null {
  return status.sandbox_active ? null : (status.shared_tenant_name ?? null);
}

export function needsDemoRoleSwitch(
  user: { rolle?: string; erfassungsmodus?: string } | null | undefined,
  canStampTime: boolean,
  targetRolle: DemoRolle
): boolean {
  if (!user) return true;
  if (targetRolle === 'admin') return user.rolle !== 'admin';
  if (targetRolle === 'kolonnenfuehrer' || targetRolle === 'kolonnenfuehrer_multi') {
    // The server returns both demo accounts as rolle "kolonnenführer"; only the
    // erfassungsmodus tells them apart.
    const modus = targetRolle === 'kolonnenfuehrer' ? 'kolonne' : 'multikolonne';
    return user.rolle !== 'kolonnenführer' || user.erfassungsmodus !== modus;
  }
  if (targetRolle === 'mitarbeiter') {
    return !canStampTime || user.rolle !== 'mitarbeiter' || user.erfassungsmodus !== 'kommen_gehen';
  }
  if (targetRolle === 'mitarbeiter_auftrag') {
    return !canStampTime || user.rolle !== 'mitarbeiter' || user.erfassungsmodus !== 'auftragsbezogen';
  }
  return false;
}

export function useDemoModeState(): { demoMode: boolean; resolved: boolean } {
  const [state, setState] = useState<{ demoMode: boolean; resolved: boolean }>(() => ({
    demoMode: cachedDemoMode === true,
    resolved: cachedDemoMode !== null,
  }));
  useEffect(() => {
    let active = true;
    void fetchDemoStatusDeduped()
      .then((res) => {
        if (!active) return;
        cachedDemoMode = Boolean(res.demo_mode);
        setState({ demoMode: cachedDemoMode, resolved: true });
      })
      .catch(() => {
        if (!active) return;
        setState((prev) => ({ demoMode: prev.demoMode, resolved: true }));
      });
    return () => {
      active = false;
    };
  }, []);
  return state;
}

export function useIsDemoMode(): boolean {
  return useDemoModeState().demoMode;
}

const NON_RETURN_PATHS = new Set(['/', '/landing', '/login', '/admin/login']);
const BACKOFFICE_PREFIXES = ['/cockpit', '/planer', '/planung', '/auswertung', '/audit', '/mitarbeiter', '/zeitmodelle', '/ressourcen', '/saetze', '/einstellungen', '/inbox', '/monatsabschluss', '/merkmale'];
// Routen mit requiresStamp (App.tsx, ms13Routes.tsx): ohne Stempel-Zugang gesperrt
const STEMPEL_PREFIXES = ['/dashboard', '/time-tracking', '/stundenzettel', '/m/stempeln', '/m/zeit'];

export function resolvePostLoginRoute(
  locationState: unknown,
  user: Parameters<typeof startrouteFor>[0]
): string {
  const fallback = startrouteFor(user);
  const from = (locationState as { from?: { pathname?: string; search?: string } } | null)?.from;
  const pathname = from?.pathname;
  if (!pathname || !pathname.startsWith('/') || NON_RETURN_PATHS.has(pathname)) {
    return fallback;
  }
  const search = typeof from?.search === 'string' ? from.search : '';
  const unterpfadVon = (prefixes: string[]) =>
    prefixes.some((p) => pathname === p || pathname.startsWith(`${p}/`));
  if (unterpfadVon(BACKOFFICE_PREFIXES) && user?.rolle === 'mitarbeiter') {
    return fallback;
  }
  if (
    unterpfadVon(STEMPEL_PREFIXES) &&
    !(pathname === '/stundenzettel' && user?.rolle === 'admin') &&
    !darfStempeln(user?.rolle, user?.erfasst_eigene_zeit)
  ) {
    return fallback;
  }
  return `${pathname}${search}`;
}

/**
 * True only for paths that stay on `origin`. Browsers treat `\` like `/` and drop
 * tab/CR/LF before parsing, so a prefix check alone lets `/\evil.example` through.
 * The router reads a path that starts with `//` as protocol-relative, so dot
 * segments that collapse into one (`/..//evil.example`) are rejected as well.
 */
export function isInAppPath(value: string, origin: string): boolean {
  if (!value.startsWith('/') || value.includes('\\')) return false;
  try {
    const url = new URL(value, origin);
    return url.origin === origin && !url.pathname.startsWith('//');
  } catch {
    return false;
  }
}

export interface OpenDemoFeatureParams {
  demoMode: boolean;
  isAuthenticated: boolean;
  user: { rolle?: string; erfassungsmodus?: string } | null | undefined;
  canStampTime: boolean;
  targetRolle: DemoRolle;
  targetRoute: string;
  demoLogin: (rolle: DemoRolle) => Promise<unknown>;
  navigate: (to: string) => void;
  fallbackRoute?: string;
}

/**
 * Oeffnet einen geschuetzten Zielbereich direkt aus Landingpage, Video-Guides oder Szenario-Hilfe.
 * Im Demo-Modus wird bei Bedarf automatisch die passende Demo-Rolle angemeldet, statt Besucher
 * ungefragt auf die Login-Seite zu schicken.
 */
export async function openDemoFeatureRoute({
  demoMode,
  isAuthenticated,
  user,
  canStampTime,
  targetRolle,
  targetRoute,
  demoLogin,
  navigate,
  fallbackRoute,
}: OpenDemoFeatureParams): Promise<void> {
  let activeDemo = demoMode;
  if (!activeDemo && cachedDemoMode === null) {
    try {
      const status = await fetchDemoStatusDeduped();
      cachedDemoMode = Boolean(status.demo_mode);
      activeDemo = cachedDemoMode;
    } catch {
      activeDemo = false;
    }
  }

  if (!activeDemo) {
    navigate(fallbackRoute ?? targetRoute);
    return;
  }

  const authUser = isAuthenticated ? user : null;
  if (needsDemoRoleSwitch(authUser, canStampTime, targetRolle)) {
    await demoLogin(targetRolle);
    if (typeof window !== 'undefined') {
      window.dispatchEvent(new CustomEvent('timestamps:sandbox-changed'));
    }
  }
  navigate(targetRoute);
}
