/**
 * Stateful mock API for urlaubskonto-matrix-badge-issue221.spec.ts (#221).
 *
 * The mock keeps the accounts, the movements and the Betriebsferien itself and
 * derives every answer from that state, as the backend does
 * (urlaubskonto_engine.py): remaining = entitlement + transfer + movements −
 * days taken. A page that reads again sees the new balance, one that does not
 * keeps the old one – that is the bug.
 *
 * Betriebsferien only show up in the matrix answer; that they also shorten
 * the consumption of vacation days is not modelled.
 */
import { expect, type Locator, type Page } from '@playwright/test';
import {
  ADMIN,
  ALEX,
  NEBEN_ANTWORTEN,
  NINA,
  NINA_KONTO_ID,
} from './urlaubskonto-fenster-issue117-daten';
import {
  ALEX_KONTO_ID,
  EINTRAEGE,
  FEIERTAGE,
  GENOMMEN,
  KATALOG,
  LOHN,
  MITARBEITER,
  STICHTAG,
  kontoVon,
  tageZwischen,
  uid,
  type Bewegung,
  type Ferien,
  type Konto,
} from './urlaubskonto-matrix-badge-issue221-daten';

type Person = Record<string, unknown>;

export type Rolle = 'admin' | 'lohn';

export interface Anfrage {
  methode: string;
  pfad: string;
  body: unknown;
}

export interface Server {
  /** Every API request of the page, in order. */
  anfragen: Anfrage[];
  /** Resturlaub per matrix answer, in order: employee name → days (null: no account). */
  matrixAntworten: Record<string, number | null>[];
  /** The next request of this kind is refused with status and text; nothing changes. */
  ablehnen: { methode: string; pfad: string; status: number; text: string } | null;
  /** The next request of this kind is carried out at once, but its answer waits for `freigeben`. */
  halten: { methode: string; pfad: RegExp } | null;
  /** Lets every held answer arrive. */
  freigeben(): void;
}

/** Writes of the ledger whose answer a test can hold back. */
export const BUCHUNG = { methode: 'POST', pfad: /^\/urlaubskonten\/bewegungen$/ };
export const STORNO = { methode: 'POST', pfad: /^\/urlaubskonten\/bewegungen\/[^/]+\/storno$/ };

/** Opens a page as admin or payroll, with the mock API. */
export async function appOeffnen(page: Page, rolle: Rolle, ziel = '/urlaubskonto'): Promise<Server> {
  const person: Person = rolle === 'admin' ? ADMIN : LOHN;
  const siehtAlles = rolle === 'admin' || rolle === 'lohn';
  const gewartet: Array<() => void> = [];
  const server: Server = {
    anfragen: [],
    matrixAntworten: [],
    ablehnen: null,
    halten: null,
    freigeben: () => {
      for (const aufloesen of gewartet.splice(0)) aufloesen();
    },
  };
  const konten: Konto[] = [kontoVon(ALEX_KONTO_ID, ALEX, 30, 0), kontoVon(NINA_KONTO_ID, NINA, 25, 0)];
  const bewegungen: Bewegung[] = [];
  const ferien: Ferien[] = [];
  let folge = 500;

  await page.addInitScript((user) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem('timestamps_refresh_token', 'visual-proof-refresh');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 })
    );
  }, person);

  await page.route('**/api/v1/**', (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const pfad = url.pathname.replace('/api/v1', '');
    const methode = req.method();
    const body = methode === 'GET' || methode === 'DELETE' ? undefined : req.postDataJSON();
    server.anfragen.push({ methode, pfad, body });

    // A held request changes the data at once; only its answer waits, as on a slow line.
    let antwort = Promise.resolve();
    if (server.halten?.methode === methode && server.halten.pfad.test(pfad)) {
      server.halten = null;
      antwort = new Promise<void>((aufloesen) => gewartet.push(aufloesen));
    }

    const json = async (daten: unknown, status = 200, headers: Record<string, string> = {}) => {
      await antwort;
      return route.fulfill({ status, contentType: 'application/json', headers, body: JSON.stringify(daten) });
    };

    if (server.ablehnen?.methode === methode && server.ablehnen.pfad === pfad) {
      const { status, text } = server.ablehnen;
      server.ablehnen = null;
      return json({ detail: text }, status);
    }

    const stand = (k: Konto) => {
      const eigene = bewegungen.filter((b) => b.user_id === k.user_id && b.periode_jahr === k.jahr);
      const bewegungenTage = eigene.reduce((summe, b) => summe + b.betrag, 0);
      return {
        jahr: k.jahr,
        jahresanspruch_tage: k.jahresanspruch_tage,
        anspruch_anteilig_tage: k.jahresanspruch_tage,
        uebertrag_tage: k.uebertrag_tage,
        uebertrag_verfallen: false,
        verfallen_am: k.verfallen_am,
        verbraucht_tage: GENOMMEN[k.user_id] ?? 0,
        bewegungen_tage: bewegungenTage,
        verbleibend_tage: k.jahresanspruch_tage + k.uebertrag_tage + bewegungenTage - (GENOMMEN[k.user_id] ?? 0),
        gesamtkontingent_tage: k.jahresanspruch_tage + k.uebertrag_tage,
      };
    };
    const zeile = (k: Konto) => ({ konto: k, stand: stand(k) });

    if (pfad === '/auth/me') return json(person);

    if (pfad === '/urlaubskonten/me') {
      const eigene = konten.find((k) => k.user_id === person.id);
      return eigene ? json(zeile(eigene)) : json({ detail: 'Kein Urlaubskonto' }, 404);
    }

    if (pfad === '/urlaubskonten' && methode === 'GET') {
      const jahr = url.searchParams.get('jahr') ?? '2026';
      const liste = konten
        .filter((k) => String(k.jahr) === jahr)
        .sort((a, b) => a.mitarbeiter_name.localeCompare(b.mitarbeiter_name))
        .map(zeile);
      return json(liste, 200, { 'x-total-count': String(liste.length) });
    }

    if (pfad === '/urlaubskonten' && methode === 'POST') {
      const daten = body as Partial<Konto>;
      if (konten.some((k) => k.user_id === daten.user_id && k.jahr === daten.jahr)) {
        return json({ detail: 'Für diesen Mitarbeiter ist in diesem Jahr bereits ein Konto angelegt.' }, 409);
      }
      const who = MITARBEITER.find((m) => m.id === daten.user_id) ?? ADMIN;
      const neu = kontoVon(uid(103), who, daten.jahresanspruch_tage ?? 0, daten.uebertrag_tage ?? 0);
      neu.jahr = daten.jahr ?? 2026;
      neu.vertreter_id = daten.vertreter_id ?? null;
      neu.eintrittsdatum = daten.eintrittsdatum ?? neu.eintrittsdatum;
      neu.austrittsdatum = daten.austrittsdatum ?? null;
      konten.push(neu);
      return json(zeile(neu), 201);
    }

    if (pfad === '/urlaubskonten/matrix') {
      const von = url.searchParams.get('von') ?? '';
      const bis = url.searchParams.get('bis') ?? '';
      // The balance of the year in which the period starts, as the backend does.
      const jahr = Number(von.slice(0, 4));
      const zeilen = MITARBEITER.map((m) => {
        const k = konten.find((x) => x.user_id === m.id && x.jahr === jahr);
        return {
          user_id: m.id,
          name: m.name,
          personalnummer: null,
          kolonne_id: null,
          kolonne_name: null,
          // Only admin and payroll read the balance of others.
          urlaub_rest_tage: siehtAlles || m.id === person.id ? (k ? stand(k).verbleibend_tage : null) : null,
          eintraege: (EINTRAEGE[m.id as string] ?? []).filter((e) => e.bis_datum >= von && e.von_datum <= bis),
        };
      });
      server.matrixAntworten.push(Object.fromEntries(zeilen.map((z) => [z.name, z.urlaub_rest_tage])));
      return json({
        von,
        bis,
        tage: tageZwischen(von, bis),
        kolonnen: [],
        betriebsferien: ferien
          .filter((f) => f.von_datum <= bis && f.bis_datum >= von)
          .map(({ von_datum, bis_datum, bezeichnung }) => ({ von_datum, bis_datum, bezeichnung })),
        feiertage: FEIERTAGE.filter((f) => von <= f.datum && f.datum <= bis),
        kollisionen: [],
        zeilen,
        total_zeilen: zeilen.length,
        limit: Number(url.searchParams.get('limit') ?? 20),
        offset: Number(url.searchParams.get('offset') ?? 0),
      });
    }

    if (pfad === '/urlaubskonten/kollisionen') return json([]);

    if (pfad === '/urlaubskonten/bewegungen' && methode === 'GET') {
      const userId = url.searchParams.get('user_id');
      const jahr = Number(url.searchParams.get('jahr'));
      return json(bewegungen.filter((b) => b.user_id === userId && b.periode_jahr === jahr));
    }

    if (pfad === '/urlaubskonten/bewegungen' && methode === 'POST') {
      const neu: Bewegung = {
        ...(body as Omit<Bewegung, 'id' | 'konto_typ' | 'storniert_bewegung_id' | 'created_at'>),
        id: uid(++folge),
        konto_typ: 'urlaub',
        storniert_bewegung_id: null,
        created_at: `${STICHTAG}T09:00:00Z`,
      };
      bewegungen.push(neu);
      return json(neu, 201);
    }

    const storno = pfad.match(/^\/urlaubskonten\/bewegungen\/([^/]+)\/storno$/);
    if (storno && methode === 'POST') {
      const orig = bewegungen.find((b) => b.id === storno[1]);
      const neu: Bewegung = {
        id: uid(++folge),
        user_id: orig?.user_id ?? '',
        konto_typ: 'urlaub',
        vorgangsart: 'storno',
        betrag: orig ? -orig.betrag : 0,
        periode_jahr: orig?.periode_jahr ?? 2026,
        gueltig_am: STICHTAG,
        grund: (body as { grund: string }).grund,
        storniert_bewegung_id: orig?.id ?? null,
        created_at: `${STICHTAG}T09:00:00Z`,
      };
      bewegungen.push(neu);
      return json(neu, 201);
    }

    const kontoPfad = pfad.match(/^\/urlaubskonten\/([^/]+)$/);
    if (kontoPfad && methode === 'PATCH') {
      const alt = konten.find((k) => k.id === kontoPfad[1]);
      if (!alt) return json({ detail: 'Urlaubskonto nicht gefunden' }, 404);
      const daten = body as Partial<Konto>;
      alt.jahresanspruch_tage = daten.jahresanspruch_tage ?? alt.jahresanspruch_tage;
      alt.uebertrag_tage = daten.uebertrag_tage ?? alt.uebertrag_tage;
      alt.vertreter_id = daten.vertreter_id ?? null;
      alt.eintrittsdatum = daten.eintrittsdatum ?? null;
      alt.austrittsdatum = daten.austrittsdatum ?? null;
      alt.notiz = daten.notiz ?? null;
      return json(zeile(alt));
    }

    if (pfad === '/abwesenheiten' && methode === 'GET') return json({ katalog: KATALOG, betriebsferien: ferien });

    if (pfad === '/abwesenheiten/betriebsferien' && methode === 'POST') {
      const daten = body as { von_datum: string; bis_datum: string; bezeichnung?: string };
      const neu: Ferien = {
        id: uid(++folge),
        von_datum: daten.von_datum,
        bis_datum: daten.bis_datum,
        bezeichnung: daten.bezeichnung || 'Betriebsferien',
        jahr: Number(daten.von_datum.slice(0, 4)),
      };
      ferien.push(neu);
      ferien.sort((a, b) => a.von_datum.localeCompare(b.von_datum));
      return json(neu, 201);
    }

    const ferienPfad = pfad.match(/^\/abwesenheiten\/betriebsferien\/([^/]+)$/);
    if (ferienPfad && methode === 'DELETE') {
      const stelle = ferien.findIndex((f) => f.id === ferienPfad[1]);
      if (stelle >= 0) ferien.splice(stelle, 1);
      return route.fulfill({ status: 204 });
    }

    if (pfad === '/kalender/mitarbeiter') {
      return json(MITARBEITER.map((m) => ({ id: m.id, name: m.name, kolonne_id: null })));
    }

    return json(pfad in NEBEN_ANTWORTEN ? NEBEN_ANTWORTEN[pfad] : []);
  });

  await page.goto(ziel);
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  return server;
}

/** A row of the matrix: its sticky first cell carries the days left. */
export function matrixzeile(page: Page, name: string): Locator {
  return page.getByTestId('abwesenheits-matrix-scroll').locator('tbody tr').filter({ hasText: name });
}

/** The badge with the remaining vacation days of a matrix row. */
export function restBadge(zeile: Locator): Locator {
  return zeile.locator('th span[title="Verbleibende Urlaubstage im Jahr"]');
}

/** A row of the admin table of the accounts. */
export function kontenzeile(page: Page, name: string): Locator {
  return page.locator('section[aria-labelledby="konten-heading"] tbody tr').filter({ hasText: name });
}
