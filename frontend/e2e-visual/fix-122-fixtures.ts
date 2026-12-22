/**
 * Mock-API und Helfer für fix-122-jahresfeld-422.spec.ts.
 *
 * Die Mock-API bildet die Jahres-Validierung der Router nach: Query(..., ge=2000,
 * le=2100) und für /urlaubskonten/me „jahr or date.today().year“. Fehlerkörper
 * entsprechen FastAPI 0.168.1 / Pydantic 2.12.4 (422) bzw. dem
 * global_exception_handler im Backend (500).
 */
import { expect, type Page } from '@playwright/test';
import {
  ADMIN,
  HEUTE,
  NEBEN_ANTWORTEN,
  bewegung,
  cockpitZeile,
  katalog,
  kontoMitStand,
  stand,
  status,
} from './fix-122-daten';

export interface Anfrage {
  method: string;
  pfad: string;
  status: number;
  jahr: string | null;
}

export interface Server {
  /** Pfade (ohne /api/v1), die aktuell mit 500 antworten. */
  defekt: Set<string>;
  protokoll: Anfrage[];
}

export type Seite = '/urlaubskonto' | '/abwesenheiten' | '/monatsabschluss';

type Json = (daten: unknown, status?: number) => Promise<void>;

/** 422 wie FastAPI für Query(..., ge=2000, le=2100); null, wenn das Jahr gilt. */
function jahrPruefen(roh: string | null): unknown {
  if (roh === null || !/^-?\d+$/.test(roh)) return null;
  const jahr = Number(roh);
  if (jahr < 2000) {
    return {
      detail: [
        {
          type: 'greater_than_equal',
          loc: ['query', 'jahr'],
          msg: 'Input should be greater than or equal to 2000',
          input: roh,
          ctx: { ge: 2000 },
        },
      ],
    };
  }
  if (jahr > 2100) {
    return {
      detail: [
        {
          type: 'less_than_equal',
          loc: ['query', 'jahr'],
          msg: 'Input should be less than or equal to 2100',
          input: roh,
          ctx: { le: 2100 },
        },
      ],
    };
  }
  return null;
}

/** POST /urlaubskonten/bewegungen: grund hat im Backend max_length=500. */
function bewegungBuchen(body: { grund?: unknown }, json: Json): Promise<void> {
  const grund = String(body.grund ?? '');
  if (grund.length > 500) {
    return json(
      {
        detail: [
          {
            type: 'string_too_long',
            loc: ['body', 'grund'],
            msg: 'String should have at most 500 characters',
            input: grund,
            ctx: { max_length: 500 },
          },
        ],
      },
      422
    );
  }
  return json(bewegung(HEUTE), 201);
}

/** Öffnet `ziel` als Admin mit Mock-API. Jeder API-Aufruf landet im Protokoll. */
export async function seiteOeffnen(page: Page, ziel: Seite): Promise<Server> {
  const server: Server = { defekt: new Set(), protokoll: [] };

  await page.addInitScript((u) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user: u, isAuthenticated: true }, version: 0 })
    );
  }, ADMIN);

  await page.route('**/api/v1/**', (route) => {
    const anfrage = route.request();
    const url = new URL(anfrage.url());
    const pfad = url.pathname.replace('/api/v1', '');
    const roh = url.searchParams.get('jahr');
    const jahr = roh === null ? HEUTE : Number(roh);
    const json: Json = (daten, status = 200) => {
      server.protokoll.push({ method: anfrage.method(), pfad, status, jahr: roh });
      return route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(daten) });
    };

    if (server.defekt.has(pfad)) {
      return json({ detail: 'Internal Server Error', error: null, request_id: null }, 500);
    }
    if (pfad === '/auth/me') return json(ADMIN);
    if (pfad === '/zeiterfassung/server-zeit') {
      return json({
        server_utc: new Date().toISOString(),
        zeitzone: 'Europe/Berlin',
        utc_offset_minuten: 60,
        zeitquelle_modus: 'system_ntp',
      });
    }

    const ungueltig = jahrPruefen(roh);
    if (ungueltig) return json(ungueltig, 422);

    if (pfad === '/urlaubskonten/me') {
      // das laufende Jahr verbraucht mehr, damit die Karten das Jahr verraten
      const verbraucht = jahr === HEUTE ? 12 : 7;
      return json({ ...kontoMitStand(jahr), stand: stand(jahr, verbraucht) });
    }
    if (pfad === '/urlaubskonten') return json([kontoMitStand(jahr)]);
    if (pfad === '/urlaubskonten/bewegungen') {
      if (anfrage.method() === 'POST') {
        return bewegungBuchen(anfrage.postDataJSON() as { grund?: unknown }, json);
      }
      return json([bewegung(jahr)]);
    }
    if (pfad === '/urlaubskonten/kollisionen') return json([]);
    if (pfad === '/abwesenheiten') return json(katalog(jahr));
    if (pfad === '/monatsabschluesse/status') return json(status(jahr));
    if (pfad === '/monatsabschluesse/periode-cockpit') {
      return json({
        jahr,
        monat: Number(url.searchParams.get('monat')),
        zeilen: [cockpitZeile(jahr)],
        retro_deltas: [],
        festgehalt_schutz_anzahl: 0,
      });
    }
    return json(pfad in NEBEN_ANTWORTEN ? NEBEN_ANTWORTEN[pfad] : []);
  });

  await page.goto(ziel);
  return server;
}

/** Das Jahresfeld im Seitenkopf. */
export function jahresFeld(page: Page) {
  return page.getByLabel('Jahr', { exact: true });
}

/** Fehlerbanner der Seite: Validierungstexte des Servers (englisch wie übersetzt) und HTTP-Fehler. */
export function fehlerBanner(page: Page) {
  return page
    .getByRole('alert')
    .filter({ hasText: /Input should be|Field required|„[^“]+“ (?:muss|ist|darf)|HTTP \d{3}/ });
}

const MESSSPANNE_MS = 400;

/**
 * Wartet, bis über eine Messspanne kein Request mehr ankommt. Negative
 * Behauptungen („es passiert nichts“) brauchen dieses Fenster, und die Seiten
 * laden beim Start mehrmals (z. B. Monatsabschluss nach dem ersten Cockpit).
 */
export async function ruhig(page: Page, server: Server): Promise<void> {
  await expect
    .poll(async () => {
      const stand = server.protokoll.length;
      await page.waitForTimeout(MESSSPANNE_MS);
      return server.protokoll.length - stand;
    })
    .toBe(0);
}

/** Tippt `text` Zeichen für Zeichen in das Jahresfeld (wie ein Mitarbeiter). */
export async function jahrTippen(page: Page, feld: ReturnType<typeof jahresFeld>, text: string): Promise<void> {
  await feld.click();
  await feld.press('ControlOrMeta+A');
  await page.keyboard.type(text);
}

export async function keinFehler(page: Page, schritt: string): Promise<void> {
  await expect(fehlerBanner(page), `${schritt}: Fehlerbanner sichtbar`).toHaveCount(0);
}
