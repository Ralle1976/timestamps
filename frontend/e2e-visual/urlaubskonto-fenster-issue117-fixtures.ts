/**
 * Mock API and helpers for urlaubskonto-fenster-issue117.spec.ts (#117). The
 * answers are a transcript of the real backend, see
 * urlaubskonto-fenster-issue117-daten.ts; every step only moves the list on.
 *
 * One timing is added: the list without inactive employees answers 700 ms
 * late, because on the real backend (18 Dec 2026) a load started before a
 * toggle overtook the one started after it.
 *
 * ISSUE117_OHNE_SYNC=1 answers like the backend before the fix (the
 * accounts do not move), which shows that the spec fails there.
 *
 * Live mode: with TIMESTAMPS_E2E_TOKEN the requests pass through to the real
 * backend (VITE_API_URL of the dev server); the answers end up in
 * `antworten` for the report.
 */
import { expect, type Locator, type Page } from '@playwright/test';
import {
  ADMIN,
  ALEX,
  KONTEN,
  NEBEN_ANTWORTEN,
  NINA,
  NINA_KONTO_ID,
  NINA_ID,
  NINA_ZURUECK,
  TOM,
} from './urlaubskonto-fenster-issue117-daten';

type Person = Record<string, unknown>;

export interface Anfrage {
  methode: string;
  pfad: string;
  body: unknown;
}

export interface Server {
  live: boolean;
  /** Every API request of the page, in order (recorded in live mode too). */
  anfragen: Anfrage[];
  /** Live mode only: last answer per method and path. */
  antworten: Record<string, unknown>;
  /** Resolves once every delayed answer has been delivered. */
  bereit(): Promise<void>;
}

/** Opens /urlaubskonto as admin, with the mock API (or live, see the header). */
export async function appOeffnen(page: Page): Promise<Server> {
  const token = process.env.TIMESTAMPS_E2E_TOKEN;
  const folgt = process.env.ISSUE117_OHNE_SYNC !== '1';
  let verspaetet = 0;
  const server: Server = {
    live: Boolean(token),
    anfragen: [],
    antworten: {},
    async bereit() {
      while (verspaetet > 0) await new Promise((loesen) => setTimeout(loesen, 20));
    },
  };
  let konten = KONTEN.offen;
  let nina: Person = NINA;
  let zurueck = false;

  await page.addInitScript(
    ({ user, zugang }) => {
      localStorage.setItem('timestamps_access_token', zugang);
      localStorage.setItem('timestamps_refresh_token', 'visual-proof-refresh');
      localStorage.setItem(
        'auth-storage',
        JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 })
      );
    },
    { user: ADMIN, zugang: token ?? 'visual-proof-token' }
  );

  await page.route('**/api/v1/**', async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const pfad = url.pathname.replace('/api/v1', '');
    const methode = req.method();
    const body: Record<string, unknown> | undefined = methode === 'GET' ? undefined : req.postDataJSON();
    server.anfragen.push({ methode, pfad, body });

    if (server.live) {
      const antwort = await route.fetch();
      if (antwort.ok() && (antwort.headers()['content-type'] ?? '').includes('json')) {
        server.antworten[`${methode} ${pfad}`] = await antwort.json();
      }
      await route.fulfill({ response: antwort });
      return;
    }

    const json = (daten: unknown, status = 200) =>
      route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(daten) });

    if (pfad === '/urlaubskonten/me') return json(KONTEN.offen[0]);
    if (pfad === '/urlaubskonten/matrix') {
      // Empty matrix for the requested period; the component needs the object.
      const leer = { tage: [], kolonnen: [], betriebsferien: [], feiertage: [], kollisionen: [], zeilen: [] };
      return json({ von: url.searchParams.get('von'), bis: url.searchParams.get('bis'), ...leer });
    }
    if (pfad === '/urlaubskonten' && methode === 'GET') return json(konten);
    if (pfad === '/urlaubskonten' && methode === 'POST') {
      if (folgt) konten = KONTEN.angelegt;
      return json(KONTEN.angelegt[2], 201);
    }
    if (pfad === `/urlaubskonten/${NINA_KONTO_ID}` && methode === 'PATCH') {
      if (folgt) konten = KONTEN.bearbeitet;
      return json(KONTEN.bearbeitet[1]);
    }
    if (pfad === `/mitarbeiter/${NINA_ID}` && methode === 'PATCH') {
      if (body?.is_active === true) {
        zurueck = true;
        nina = NINA_ZURUECK;
        if (folgt) konten = KONTEN.wieder;
      } else {
        // The typed or the offered date ends the employment on the master.
        nina = { ...nina, austrittsdatum: String(body?.austrittsdatum), is_active: false };
        if (folgt) konten = zurueck ? KONTEN.erneut : KONTEN.austritt;
      }
      return json(nina);
    }
    if (pfad === '/mitarbeiter' && methode === 'GET') {
      const inaktive = url.searchParams.get('include_inactive') === 'true';
      if (!inaktive) {
        verspaetet += 1;
        await new Promise((loesen) => setTimeout(loesen, 700));
        verspaetet -= 1;
      }
      return json([ALEX, ...(nina.is_active || inaktive ? [nina] : []), TOM]);
    }
    if (pfad === '/kalender/mitarbeiter') {
      const option = (p: Person) => ({ id: p.id, name: p.name, kolonne_id: null });
      return json([option(ALEX), ...(nina.is_active ? [option(nina)] : []), option(TOM)]);
    }
    if (pfad === '/auth/me') return json(ADMIN);
    return json(pfad in NEBEN_ANTWORTEN ? NEBEN_ANTWORTEN[pfad] : []);
  });

  await page.goto('/urlaubskonto');
  await expect(page.getByRole('heading', { name: /Urlaubskonten aller Mitarbeiter/ })).toBeVisible();
  return server;
}

/** The row of an employee in the admin table. */
export function kontenzeile(page: Page, name: string): Locator {
  return page.locator('section[aria-labelledby="konten-heading"] tbody tr').filter({ hasText: name });
}

/** dd.MM.yyyy from an ISO date, as a string (no time zone influence). */
export function deDatum(iso: string): string {
  return `${iso.slice(8, 10)}.${iso.slice(5, 7)}.${iso.slice(0, 4)}`;
}
