/**
 * Mock API and helpers for urlaubskonto-vertreter-222.spec.ts (#222). The
 * answers are transcripts of the real backend, see
 * urlaubskonto-vertreter-222-daten.ts.
 *
 * ISSUE222_VOR_DEM_FIX=1 answers without vertreter_name and vertreter_aktiv,
 * as the backend did before the fix, which shows that the spec fails there.
 *
 * Live mode: with TIMESTAMPS_E2E_TOKEN (admin) the requests pass through to the
 * real backend (seeded once with live_stack.py vorbereiten; startzustand puts
 * Nina's account back to the start of the workflow before each test). The
 * browser reaches the backend over the proxy of the dev server (VITE_API_BASE_URL
 * = address of the dev server, VITE_API_URL = address of the backend), because
 * a direct cross-origin call fails in the browser on CORS. The answers end up
 * in `antworten` for the report.
 */
import { expect, type Locator, type Page } from '@playwright/test';
import { ADMIN, NEBEN_ANTWORTEN, NINA_ID } from './urlaubskonto-fenster-issue117-daten';
import {
  BEN_ID,
  KONTEN,
  LAUFEND,
  NINA_KONTO_ID,
  TOM_ID,
  WAHL,
  type Stand,
  type Zeile,
} from './urlaubskonto-vertreter-222-daten';

export interface Anfrage {
  methode: string;
  pfad: string;
  body: unknown;
}

export interface Server {
  live: boolean;
  /** Every API request of the page, in order (recorded in live mode too). */
  anfragen: Anfrage[];
  /** Live mode only: last answer of the account list. */
  antworten: Record<string, unknown>;
}

const LEERE_MATRIX = { tage: [], kolonnen: [], betriebsferien: [], feiertage: [], kollisionen: [], zeilen: [] };

/**
 * Live mode: Nina's account back to the start of the workflow, Ben as deputy –
 * the workflow before ended without one. In the page, before the route is
 * registered, so that the two calls stay out of the record.
 */
async function startzustand(page: Page, token: string): Promise<void> {
  await page.goto('/');
  const fehler: string | null = await page.evaluate(
    async ({ zugang, jahr, nina, ben }) => {
      const kopf = { authorization: `Bearer ${zugang}` };
      const liste = await fetch(`/api/v1/urlaubskonten?jahr=${jahr}&limit=500`, { headers: kopf });
      if (!liste.ok) return `GET /urlaubskonten: ${liste.status}`;
      const zeilen: { konto: Record<string, unknown> }[] = await liste.json();
      const konto = zeilen.find((z) => z.konto.user_id === nina)?.konto;
      if (!konto) return 'kein Urlaubskonto von Nina Neu – zuerst live_stack.py vorbereiten';
      // As the edit form sends its fields: every field, None leaves a value as it is.
      const patch = await fetch(`/api/v1/urlaubskonten/${konto.id}`, {
        method: 'PATCH',
        headers: { ...kopf, 'content-type': 'application/json' },
        body: JSON.stringify({
          jahresanspruch_tage: konto.jahresanspruch_tage,
          uebertrag_tage: konto.uebertrag_tage,
          vertreter_id: ben,
          eintrittsdatum: konto.eintrittsdatum,
          austrittsdatum: konto.austrittsdatum,
          notiz: konto.notiz,
        }),
      });
      return patch.ok ? null : `PATCH /urlaubskonten: ${patch.status}`;
    },
    { zugang: token, jahr: LAUFEND, nina: NINA_ID, ben: BEN_ID }
  );
  if (fehler) throw new Error(`Live-Startzustand: ${fehler}`);
}

/** Opens /urlaubskonto as admin, with the mock API (or live, see the header). */
export async function appOeffnen(page: Page): Promise<Server> {
  const token = process.env.TIMESTAMPS_E2E_TOKEN;
  const vorDemFix = process.env.ISSUE222_VOR_DEM_FIX === '1';
  const server: Server = { live: Boolean(token), anfragen: [], antworten: {} };
  if (server.live) await startzustand(page, token as string);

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

  // The mock keeps the state of the accounts: a PATCH moves Nina's account to
  // the recorded answer, as the backend keeps the deputy it was given.
  let stand: Stand = 'ben';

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

    const liste = structuredClone(KONTEN[stand]) as Zeile[];
    // Before the fix the backend did not tell which deputy an account has.
    if (vorDemFix) {
      for (const { konto } of liste) {
        delete konto.vertreter_name;
        delete konto.vertreter_aktiv;
      }
    }
    const eigene = liste.find((z) => z.konto.user_id === ADMIN.id);

    if (pfad === '/urlaubskonten/me') return json(eigene);
    if (pfad === '/urlaubskonten' && methode === 'GET') return json(liste);
    if (pfad === '/urlaubskonten/matrix') {
      // Empty matrix for the requested period; the component needs the object.
      return json({ von: url.searchParams.get('von'), bis: url.searchParams.get('bis'), ...LEERE_MATRIX });
    }
    if (pfad === `/urlaubskonten/${NINA_KONTO_ID}` && methode === 'PATCH') {
      const vertreter = body?.vertreter_id;
      stand = vertreter === BEN_ID ? 'ben' : vertreter === TOM_ID ? 'tom' : 'keiner';
      return json(liste.find((z) => z.konto.id === NINA_KONTO_ID));
    }
    if (pfad === '/auth/me') return json(ADMIN);
    if (pfad === '/kalender/mitarbeiter') return json(WAHL);
    return json(pfad in NEBEN_ANTWORTEN ? NEBEN_ANTWORTEN[pfad] : []);
  });

  await page.goto('/urlaubskonto');
  await expect(page.getByRole('heading', { name: 'Urlaubskonto & Abwesenheitsplaner' })).toBeVisible();
  return server;
}

/** The row of an employee in the admin table (a row also carries the name of its deputy). */
export function kontenzeile(page: Page, name: string): Locator {
  return page
    .locator('section[aria-labelledby="konten-heading"] tbody tr')
    .filter({ has: page.getByRole('button', { name: `Urlaubskonto von ${name} bearbeiten` }) });
}

/**
 * Takes the route off after the test: in live mode a request reaching the
 * pass-through during the teardown fails the run with "Test ended." although
 * the test passed. Calls in flight finish, later ones go unrecorded.
 */
export async function serverSchliessen(page: Page): Promise<void> {
  await page.unrouteAll({ behavior: 'wait' });
}

/** The deputy line under the name of a row; nothing there without a deputy. */
export function vertreterFuss(zeile: Locator): Locator {
  return zeile.locator('td').first().locator('span', { hasText: /^Vertreter: / });
}

/** dd.MM.yyyy from an ISO date, as a string (no time zone influence). */
export function deDatum(iso: string): string {
  return `${iso.slice(8, 10)}.${iso.slice(5, 7)}.${iso.slice(0, 4)}`;
}

/** n,0 from a number of days, as the page prints it. */
export function tage(wert: number): string {
  return `${wert.toFixed(1).replace('.', ',')} Tage`;
}
