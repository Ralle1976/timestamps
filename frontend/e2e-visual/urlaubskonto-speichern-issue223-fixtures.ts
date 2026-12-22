/**
 * Mock API and helpers for the specs of #223
 * (urlaubskonto-speichern-issue223.spec.ts, urlaubskonto-ledger-issue223.spec.ts).
 * The server answers in the shapes of the routers (urlaubskonto-speichern-
 * issue223-router.ts) over modelled data (…-daten.ts). Single answers are held
 * back until the test releases them: the answer of a save then arrives after
 * the year was switched – the case of the ticket.
 */
import { expect, type Page, type Response } from '@playwright/test';
import { jahresFeld, jahrTippen } from './fix-122-fixtures';
import { ADMIN, ALEX, NINA, TOM } from './urlaubskonto-fenster-issue117-daten';
import {
  ALEX_LAUFEND_ID,
  BEWEGUNG_LAUFEND_ID,
  bewegungenAnfang,
  kontenAnfang,
  type Zeile,
} from './urlaubskonto-speichern-issue223-daten';
import {
  anfrageSchluessel,
  anfrageVon,
  antworten,
  type Anfrage,
  type Zustand,
} from './urlaubskonto-speichern-issue223-router';

export interface Server {
  /** Every request of the page, in the order of arrival. */
  anfragen: Anfrage[];
  /** Number of answers held back right now. */
  wartend(): number;
  /** Holds back the next answer with this key (see `anfrageSchluessel`). */
  anhalten(schluessel: string): void;
  /** Lets every held answer arrive. */
  freigeben(): void;
  /** The next answer with this key fails with `status` and `detail`; held back
   * together with `anhalten`, it fails only after `freigeben`. */
  ablehnen(schluessel: string, status: number, detail: string): void;
}

export const LISTE = (jahr: number) => anfrageSchluessel('GET', '/urlaubskonten', jahr);
export const ALEX_PATCH = anfrageSchluessel('PATCH', `/urlaubskonten/${ALEX_LAUFEND_ID}`);
export const ANLAGE = anfrageSchluessel('POST', '/urlaubskonten');
export const BUCHUNG = anfrageSchluessel('POST', '/urlaubskonten/bewegungen');
export const STORNO = anfrageSchluessel(
  'POST',
  `/urlaubskonten/bewegungen/${BEWEGUNG_LAUFEND_ID}/storno`
);

export interface Anfang {
  /** Konten je Jahr; standardmäßig Alex und Nina im laufenden Jahr, Nina im Vorjahr. */
  konten?: Map<number, Zeile[]>;
  /** Mitarbeiter, die die Seite kennt; standardmäßig Nina, Alex und Tom. */
  personen?: Record<string, unknown>[];
}

/** Logs the page in as admin and installs the mock API, without opening the page. */
export async function serverEinrichten(page: Page, anfang: Anfang = {}): Promise<Server> {
  const zustand: Zustand = {
    konten: anfang.konten ?? kontenAnfang(),
    bewegungen: bewegungenAnfang(),
    personen: anfang.personen ?? [NINA, ALEX, TOM],
    halten: new Set(),
    ablehnen: new Map(),
    angehalten: [],
  };
  const server: Server = {
    anfragen: [],
    wartend: () => zustand.angehalten.length,
    anhalten: (schluessel) => {
      zustand.halten.add(schluessel);
    },
    freigeben: () => {
      for (const aufloesen of zustand.angehalten.splice(0)) aufloesen();
    },
    ablehnen: (schluessel, status, detail) => {
      zustand.ablehnen.set(schluessel, { status, detail });
    },
  };

  await page.addInitScript(
    ({ user, zugang }) => {
      localStorage.setItem('timestamps_access_token', zugang);
      localStorage.setItem('timestamps_refresh_token', 'visual-proof-refresh');
      localStorage.setItem(
        'auth-storage',
        JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 })
      );
    },
    { user: ADMIN, zugang: 'visual-proof-token' }
  );

  await page.route('**/api/v1/**', async (route) => {
    const anfrage = anfrageVon(route);
    server.anfragen.push(anfrage);
    const schluessel = anfrageSchluessel(anfrage.methode, anfrage.pfad, anfrage.jahr);
    // The request has arrived; from here its answer may wait.
    if (zustand.halten.delete(schluessel)) {
      await new Promise<void>((aufloesen) => zustand.angehalten.push(aufloesen));
    }
    await antworten(route, zustand, anfrage);
  });
  return server;
}

/** Opens /urlaubskonto as admin with the mock API. */
export async function appOeffnen(page: Page, anfang?: Anfang): Promise<Server> {
  const server = await serverEinrichten(page, anfang);
  await seiteOeffnen(page);
  return server;
}

/** Opens the page and waits for its heading. */
export async function seiteOeffnen(page: Page): Promise<void> {
  await page.goto('/urlaubskonto');
  await expect(
    page.getByRole('heading', { name: 'Urlaubskonto & Abwesenheitsplaner' })
  ).toBeVisible();
}

/** Waits until no further request arrives over a measuring span. */
export async function ruhig(page: Page, server: Server): Promise<void> {
  await expect
    .poll(async () => {
      const stand = server.anfragen.length;
      await page.waitForTimeout(400);
      return server.anfragen.length - stand;
    })
    .toBe(0);
}

/** Waits until the request with this key has arrived and is held back. */
export async function wartetAuf(schluessel: string, server: Server): Promise<void> {
  const da = () =>
    server.anfragen.some((a) => anfrageSchluessel(a.methode, a.pfad, a.jahr) === schluessel);
  await expect.poll(da).toBe(true);
  await expect.poll(() => server.wartend()).toBeGreaterThan(0);
}

/**
 * Lets the held answers arrive and waits until the answer to the request with
 * this key is processed: it is completely there and no further request follows.
 */
export async function antwortFreigeben(
  page: Page,
  server: Server,
  schluessel: string
): Promise<void> {
  const antwort = page.waitForResponse((r: Response) => {
    const req = r.request();
    const url = new URL(req.url());
    return (
      anfrageSchluessel(req.method(), url.pathname.replace('/api/v1', ''), url.searchParams.get('jahr')) ===
      schluessel
    );
  });
  server.freigeben();
  await (await antwort).finished();
  await ruhig(page, server);
}

/**
 * Years of the GET requests to `pfad`, in order; repeats in a row count once
 * (the dev server mounts effects twice).
 */
export function jahresWechsel(server: Server, pfad: string): number[] {
  const alle = server.anfragen
    .filter((a) => a.methode === 'GET' && a.pfad === pfad)
    .map((a) => Number(a.jahr));
  return alle.filter((j, i) => i === 0 || j !== alle[i - 1]);
}

/** Writes of the page for the report. */
export function schreibzugriffe(server: Server): Anfrage[] {
  return server.anfragen.filter((a) => a.methode !== 'GET');
}

/** Sets the year of the page to `jahr`, typed digit by digit. */
export async function jahrWechseln(page: Page, jahr: number): Promise<void> {
  const feld = jahresFeld(page);
  await jahrTippen(page, feld, String(jahr));
  await expect(feld).toHaveValue(String(jahr));
}

/** Heading of the admin list with the year it shows. */
export function kontenUeberschrift(page: Page, jahr: number) {
  return page.getByRole('heading', {
    name: `Urlaubskonten aller Mitarbeiter (${jahr})`,
  });
}

/** The note instead of the own card: the admin has no account in that year. */
export function eigeneLeer(page: Page, jahr: number) {
  return page.getByText(
    `Für ${jahr} ist für Ihr Konto noch kein individuelles Urlaubskonto angelegt.`
  );
}
