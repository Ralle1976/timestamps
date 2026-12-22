/**
 * Mock API for the spec of #237 (auth-sitzungspruefung-issue237.spec.ts). The
 * server is in one of three states: `online` (answers /auth/me with the admin
 * and the other paths like the recorded backend), `ausfall` (no answer reaches
 * the page – as little reaches it as with `route.abort('failed')` in the audit)
 * or `{ me, refresh }` (/auth/me answers with `me`; a refresh answers with
 * `refresh` – 401 unless said otherwise, or nothing at all with 'ausfall' –,
 * the rest answers as online).
 *
 * The sign-in is written once per tab: a full page load of the login portal
 * after a 401 must not put the tokens back. The tenant branding is cached as
 * after its first successful load (a returning user has it): ThemeProvider
 * reads it at the first paint and asks for it again only when the sign-in or
 * the tenant changes – without the cache the default theme would remain after
 * an outage at the opening.
 */
import type { Page, Route } from '@playwright/test';
import { ADMIN, NEBEN_ANTWORTEN } from './urlaubskonto-fenster-issue117-daten';
import { KPI, MATRIX, MITARBEITER_OPTIONEN } from './ms11-fixtures';

export type ServerLage = 'online' | 'ausfall' | { me: number; refresh?: number | 'ausfall' };

export interface Server {
  /** Every request of the page as „METHOD /pfad“, in the order of arrival. */
  anfragen: string[];
  lage: ServerLage;
}

export interface Anfang {
  /** `auth-storage` of the stored sign-in; false is the legacy state of the bug: tokens without a stored sign-in. */
  angemeldet?: boolean;
  /** Paths (without /api/v1) that never get an answer, whatever the server state – a request that hangs until its timeout. */
  haengt?: string[];
}

// What the cockpit asks for beyond the shared side answers; an empty list
// instead of the KPI lets the page end in the error boundary.
const ONLINE_ANTWORTEN: Record<string, unknown> = {
  ...NEBEN_ANTWORTEN,
  '/cockpit/kpi': KPI,
  '/kalender/matrix': MATRIX,
  '/kalender/mitarbeiter': MITARBEITER_OPTIONEN,
};

/** Writes tokens and the stored sign-in, installs the mock API and leaves the page unopened. */
export async function sitzungEinrichten(page: Page, anfang: Anfang = {}): Promise<Server> {
  const server: Server = { anfragen: [], lage: 'ausfall' };
  await page.addInitScript(
    ({ user, zugang, angemeldet, branding }) => {
      if (sessionStorage.getItem('issue-237-sitzung')) return;
      sessionStorage.setItem('issue-237-sitzung', '1');
      localStorage.setItem('timestamps_access_token', zugang);
      localStorage.setItem('timestamps_refresh_token', 'visual-proof-refresh');
      localStorage.setItem(`timestamps_tenant_branding:${user.tenant_id}`, JSON.stringify(branding));
      localStorage.setItem(
        'auth-storage',
        JSON.stringify({ state: { user: angemeldet ? user : null, isAuthenticated: angemeldet }, version: 0 })
      );
    },
    {
      user: ADMIN,
      zugang: 'visual-proof-token',
      angemeldet: anfang.angemeldet ?? true,
      branding: NEBEN_ANTWORTEN['/branding'],
    }
  );

  const json = (route: Route, inhalt: unknown, status = 200) =>
    route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(inhalt) });
  await page.route('**/api/v1/**', (route) => {
    const pfad = new URL(route.request().url()).pathname.replace('/api/v1', '');
    server.anfragen.push(`${route.request().method()} ${pfad}`);
    if (anfang.haengt?.includes(pfad)) return;
    if (server.lage === 'ausfall') return route.abort('failed');
    if (server.lage === 'online') {
      if (pfad === '/auth/me') return json(route, ADMIN);
      return json(route, pfad in ONLINE_ANTWORTEN ? ONLINE_ANTWORTEN[pfad] : []);
    }
    // The body as the backend sends it with that status.
    if (pfad === '/auth/me') {
      return json(route, { detail: server.lage.me === 401 ? 'Nicht angemeldet' : 'Internal Server Error' }, server.lage.me);
    }
    if (pfad === '/auth/refresh') {
      if (server.lage.refresh === 'ausfall') return route.abort('failed');
      return json(route, { detail: 'Refresh token invalid' }, server.lage.refresh ?? 401);
    }
    return json(route, pfad in ONLINE_ANTWORTEN ? ONLINE_ANTWORTEN[pfad] : []);
  });
  return server;
}

/** Number of session checks that reached the server. */
export function pruefungen(server: Server): number {
  return server.anfragen.filter((a) => a === 'GET /auth/me').length;
}

export interface Stand {
  /** Path of the page. */
  pfad: string;
  /** `state` of `auth-storage`, as the audit read it. */
  sitzung: { isAuthenticated: boolean; user: string | null };
  /** Whether both tokens are still in the localStorage. */
  tokens: boolean;
  /** Whether the notice of the session check stands on the page. */
  hinweis: boolean;
  /** Whether the form of the login stands on the page. */
  login: boolean;
}

/** Reads the page and its storage; for the report and for the assertions. */
export function stand(page: Page): Promise<Stand> {
  return page.evaluate(() => {
    const sitzung = JSON.parse(localStorage.getItem('auth-storage') ?? '{}').state ?? {};
    return {
      pfad: window.location.pathname,
      sitzung: { isAuthenticated: Boolean(sitzung.isAuthenticated), user: sitzung.user?.email ?? null },
      tokens: Boolean(
        localStorage.getItem('timestamps_access_token') && localStorage.getItem('timestamps_refresh_token')
      ),
      hinweis: Boolean(document.querySelector('[data-testid="sitzungspruefung-hinweis"]')),
      login: [...document.querySelectorAll('button')].some(
        (knopf) => (knopf.textContent ?? '').trim() === 'Anmelden'
      ),
    };
  });
}
