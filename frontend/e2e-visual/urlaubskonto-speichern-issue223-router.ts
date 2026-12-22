/**
 * Router of the mock API for #223: answers a request of the page in the shape
 * of the backend router. Writes change the data in
 * urlaubskonto-speichern-issue223-daten.ts; what the fixture entered under
 * `ablehnen` makes a single answer fail.
 */
import type { Route } from '@playwright/test';
import { ADMIN, NEBEN_ANTWORTEN } from './urlaubskonto-fenster-issue117-daten';
import {
  buchungAnlegen,
  kontoAendern,
  kontoAnlegen,
  stornoAnlegen,
  type Zeile,
} from './urlaubskonto-speichern-issue223-daten';
import { LAUFEND } from './urlaubskonto-vorjahr-issue225-daten';

export interface Anfrage {
  methode: string;
  pfad: string;
  /** Query `jahr` and `q` as sent; null when the request does not carry them. */
  jahr: string | null;
  suche: string | null;
  /** Body of a write; GET requests have none. */
  body: unknown;
}

export interface Zustand {
  konten: Map<number, Zeile[]>;
  bewegungen: Record<string, unknown>[];
  /** Mitarbeiter, die die Seite kennt; ein Konto wird für die Person des `user_id` angelegt. */
  personen: Record<string, unknown>[];
  halten: Set<string>;
  ablehnen: Map<string, { status: number; detail: string }>;
  angehalten: Array<() => void>;
}

const LEERE_MATRIX = { tage: [], kolonnen: [], betriebsferien: [], feiertage: [], kollisionen: [], zeilen: [] };

/** Key of a request: method, path without /api/v1 and the year of the query. */
export function anfrageSchluessel(methode: string, pfad: string, jahr?: string | number | null): string {
  return `${methode} ${pfad}${jahr == null ? '' : `?jahr=${jahr}`}`;
}

/** The request of the route as the log shows it. */
export function anfrageVon(route: Route): Anfrage {
  const req = route.request();
  const url = new URL(req.url());
  const methode = req.method();
  return {
    methode,
    pfad: url.pathname.replace('/api/v1', ''),
    jahr: url.searchParams.get('jahr'),
    suche: url.searchParams.get('q'),
    body: methode === 'GET' ? undefined : (req.postDataJSON() as Record<string, unknown>),
  };
}

/** Answers a request in the shape of its router. */
export function antworten(route: Route, zustand: Zustand, anfrage: Anfrage): Promise<void> {
  const url = new URL(route.request().url());
  const json = (inhalt: unknown, status = 200, kopf?: Record<string, string>) =>
    route.fulfill({
      status,
      headers: { 'content-type': 'application/json', ...kopf },
      body: JSON.stringify(inhalt),
    });
  const schluessel = anfrageSchluessel(anfrage.methode, anfrage.pfad, anfrage.jahr);
  const fehler = zustand.ablehnen.get(schluessel);
  zustand.ablehnen.delete(schluessel);
  if (fehler) return json({ detail: fehler.detail }, fehler.status);

  const { methode, pfad, body } = anfrage;
  const daten = (body ?? {}) as Record<string, unknown>;
  const jahr = Number(anfrage.jahr ?? LAUFEND);
  const konten = zustand.konten.get(jahr) ?? [];
  const param = (name: string) => url.searchParams.get(name);

  if (pfad === '/auth/me') return json(ADMIN);
  if (pfad === '/kalender/mitarbeiter') {
    const option = (p: Record<string, unknown>) => ({ id: p.id, name: p.name, kolonne_id: null });
    return json(zustand.personen.map(option));
  }
  if (pfad === '/urlaubskonten/me') {
    const eigene = konten.find((z) => z.konto.user_id === ADMIN.id);
    return eigene ? json(eigene) : json({ detail: 'Urlaubskonto nicht gefunden' }, 404);
  }
  if (pfad === '/urlaubskonten' && methode === 'GET') {
    const q = (anfrage.suche ?? '').toLowerCase();
    const limit = Number(param('limit') ?? 20);
    const offset = Number(param('offset') ?? 0);
    const treffer = konten.filter((z) => String(z.konto.mitarbeiter_name).toLowerCase().includes(q));
    return json(treffer.slice(offset, offset + limit), 200, { 'x-total-count': String(treffer.length) });
  }
  if (pfad === '/urlaubskonten' && methode === 'POST') {
    // Wie der Service: ein zweites Konto derselben Person im selben Jahr ist ein 409.
    if (konten.some((z) => z.konto.user_id === daten.user_id)) {
      return json({ detail: `Es existiert bereits ein Urlaubskonto für ${daten.jahr}` }, 409);
    }
    return json(kontoAnlegen(zustand.konten, daten, zustand.personen), 201);
  }
  if (methode === 'PATCH') {
    const z = [...zustand.konten.values()].flat().find((k) => k.konto.id === pfad.split('/')[2]);
    return z ? json(kontoAendern(z, daten)) : json({ detail: 'Urlaubskonto nicht gefunden' }, 404);
  }
  if (pfad === '/urlaubskonten/bewegungen' && methode === 'GET') {
    return json(zustand.bewegungen.filter((b) => b.user_id === param('user_id') && b.periode_jahr === jahr));
  }
  if (pfad === '/urlaubskonten/bewegungen' && methode === 'POST') {
    return json(buchungAnlegen(zustand.bewegungen, daten), 201);
  }
  const storno = pfad.match(/^\/urlaubskonten\/bewegungen\/([^/]+)\/storno$/);
  if (storno) return json(stornoAnlegen(zustand.bewegungen, storno[1], String(daten.grund ?? '')), 201);
  if (pfad === '/urlaubskonten/matrix') {
    return json({ von: param('von'), bis: param('bis'), ...LEERE_MATRIX });
  }
  return json(pfad in NEBEN_ANTWORTEN ? NEBEN_ANTWORTEN[pfad] : []);
}
