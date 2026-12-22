/**
 * Mock API and helpers for urlaubskonto-vorjahr-issue225.spec.ts (#225). The
 * answers are transcripts of the real backend, see
 * urlaubskonto-vorjahr-issue225-daten.ts: the balances with the fix and, as
 * a second recording, the ones the backend gave before.
 *
 * ISSUE225_MIT_HEUTE=1 answers for the closed year like the backend before
 * the fix (the transfer does not count), which shows that the spec fails
 * there.
 *
 * Live mode: with TIMESTAMPS_E2E_TOKEN (admin) or TIMESTAMPS_E2E_TOKEN_MITARBEITER
 * the requests pass through to the real backend. The browser reaches it over
 * the proxy of the dev server (VITE_API_BASE_URL = address of the dev server,
 * VITE_API_URL = address of the backend), because a direct cross-origin call
 * fails in the browser on CORS. The answers end up in `antworten` for the
 * report.
 */
import { expect, type Locator, type Page } from '@playwright/test';
import {
  ADMIN,
  ALEX,
  NEBEN_ANTWORTEN,
  NINA,
} from './urlaubskonto-fenster-issue117-daten';
import {
  KONTEN,
  LAUFEND,
  NINA_GESPEICHERT,
  NINA_KONTO_ID,
  VORJAHR,
} from './urlaubskonto-vorjahr-issue225-daten';

type Person = Record<string, unknown>;

export type Rolle = 'admin' | 'mitarbeiter';

export interface Anfrage {
  methode: string;
  pfad: string;
  body: unknown;
  jahr: string | null;
}

export interface Server {
  live: boolean;
  /** Every API request of the page, in order (recorded in live mode too). */
  anfragen: Anfrage[];
  /** Live mode only: last answer per method and path with its year. */
  antworten: Record<string, unknown>;
}

const LEERE_MATRIX = { tage: [], kolonnen: [], betriebsferien: [], feiertage: [], kollisionen: [], zeilen: [] };

/** Opens /urlaubskonto as admin or as Nina, with the mock API (or live, see the header). */
export async function appOeffnen(page: Page, rolle: Rolle): Promise<Server> {
  const token =
    rolle === 'admin' ? process.env.TIMESTAMPS_E2E_TOKEN : process.env.TIMESTAMPS_E2E_TOKEN_MITARBEITER;
  const person: Person = rolle === 'admin' ? ADMIN : NINA;
  const mitHeute = process.env.ISSUE225_MIT_HEUTE === '1';
  const server: Server = { live: Boolean(token), anfragen: [], antworten: {} };

  await page.addInitScript(
    ({ user, zugang }) => {
      localStorage.setItem('timestamps_access_token', zugang);
      localStorage.setItem('timestamps_refresh_token', 'visual-proof-refresh');
      localStorage.setItem(
        'auth-storage',
        JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 })
      );
    },
    { user: person, zugang: token ?? 'visual-proof-token' }
  );

  await page.route('**/api/v1/**', async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const pfad = url.pathname.replace('/api/v1', '');
    const methode = req.method();
    const roh = url.searchParams.get('jahr');
    const body: Record<string, unknown> | undefined = methode === 'GET' ? undefined : req.postDataJSON();
    server.anfragen.push({ methode, pfad, body, jahr: roh });

    if (server.live) {
      const antwort = await route.fetch();
      if (antwort.ok() && (antwort.headers()['content-type'] ?? '').includes('json')) {
        server.antworten[`${methode} ${pfad}?jahr=${roh}`] = await antwort.json();
      }
      await route.fulfill({ response: antwort });
      return;
    }

    const json = (daten: unknown, status = 200) =>
      route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(daten) });

    // Before the fix the backend counted a closed year with today's date.
    const jahr = roh === null ? LAUFEND : Number(roh);
    const liste =
      mitHeute && jahr === VORJAHR
        ? KONTEN.vorjahrVorDemFix
        : KONTEN[jahr === VORJAHR ? 'vorjahr' : 'laufend'];
    const eigene = liste.find((z) => z.konto.user_id === person.id);

    if (pfad === '/urlaubskonten/me') return json(eigene);
    if (pfad === '/urlaubskonten' && methode === 'GET') return json(liste);
    if (pfad === '/urlaubskonten/matrix') {
      // Empty matrix for the requested period; the component needs the object.
      return json({ von: url.searchParams.get('von'), bis: url.searchParams.get('bis'), ...LEERE_MATRIX });
    }
    if (pfad === `/urlaubskonten/${NINA_KONTO_ID}` && methode === 'PATCH') return json(NINA_GESPEICHERT);
    if (pfad === '/auth/me') return json(person);
    if (pfad === '/kalender/mitarbeiter') {
      const option = (p: Person) => ({ id: p.id, name: p.name, kolonne_id: null });
      return json([option(ALEX), option(NINA)]);
    }
    return json(pfad in NEBEN_ANTWORTEN ? NEBEN_ANTWORTEN[pfad] : []);
  });

  await page.goto('/urlaubskonto');
  await expect(page.getByRole('heading', { name: 'Urlaubskonto & Abwesenheitsplaner' })).toBeVisible();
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

/** n,0 from a number of days, as the page prints it. */
export function tage(wert: number): string {
  return `${wert.toFixed(1).replace('.', ',')} Tage`;
}
