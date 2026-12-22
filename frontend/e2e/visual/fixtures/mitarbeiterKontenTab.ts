/**
 * Employee drawer > tab "Konten (+/-)" > "Urlaubskonto (Tage)" with mocked
 * answers (#108). Auth and the basic answers come from ms12.mock.ts; the
 * answers of this page are registered on top of them.
 */
import { expect, type Locator, type Page } from '@playwright/test';
import { API, MA_USER, STAND, mitMockApi } from '../ms12.mock';

/** The tab's own root; the layout gate measures inside it. */
export const KONTEN_TAB = '[data-testid="drawer-konten-tab"]';
/** The ledger: table from sm upwards, stacked list below. */
export const LEDGER = '[data-testid="konto-ledger"]';

const MITARBEITER = {
  id: MA_USER,
  email: 'max@demo.local',
  name: 'Max Mustermann',
  vorname: 'Max',
  nachname: 'Mustermann',
  namenskuerzel: 'MM',
  personalnummer: '101',
  abteilung: 'Tiefbau',
  rolle: 'mitarbeiter',
  kolonne_id: null,
  erfasst_eigene_zeit: true,
  is_active: true,
};

const AZK_UEBERSICHT = {
  user_id: MA_USER,
  jahr: 2026,
  soll_stunden_gesamt: 160,
  ist_stunden_gesamt: 163.5,
  erarbeitet_saldo_stunden: 3.5,
  bewegungen_summe_stunden: -2,
  aktueller_saldo_stunden: 1.5,
  monate: [],
  bewegungen: [],
};

export const GRUND = 'Korrektur laut Lohnabrechnung Dezember, Nachtrag halber Tag';

/** A ledger row; the fields every row shares are added when it is answered. */
export interface Bewegung {
  id: string;
  vorgangsart: string;
  betrag: number;
  grund?: string;
  storniert_bewegung_id?: string | null;
}

export function bewegung(
  id: string,
  vorgangsart: string,
  betrag: number,
  grund: string = GRUND,
  storniert: string | null = null
): Bewegung {
  return { id, vorgangsart, betrag, grund, storniert_bewegung_id: storniert };
}

/** Correction, paid-out day and its reversal: one row per state of the storno column. */
export const START_LEDGER: Bewegung[] = [
  bewegung('b-korr', 'korrektur', 1),
  bewegung('b-ausz', 'auszahlung', -3),
  bewegung('st-ausz', 'storno', 3, 'Falscher Tag abgebucht', 'b-ausz'),
];

/** What the page sent, in order. */
export interface Buchung {
  path: string;
  body: Record<string, unknown>;
}

export async function mitKontenAntworten(
  page: Page,
  optionen: { standStatus?: number; bewegungen?: Bewegung[] } = {}
): Promise<Buchung[]> {
  await mitMockApi(page);
  const zeilen: Bewegung[] = [...(optionen.bewegungen ?? [])];
  const buchungen: Buchung[] = [];
  const antwort = (b: Bewegung, gueltig_am: string) => ({
    tenant_id: 't',
    user_id: MA_USER,
    konto_typ: 'urlaub',
    periode_jahr: 2026,
    periode_monat: null,
    lohn_export_batch_id: null,
    actor_user_id: null,
    created_at: `${gueltig_am}T08:00:00Z`,
    gueltig_am,
    ...b,
  });

  // The list is called without a query string: a glob with "?" would miss it.
  await page.route(/\/api\/v1\/mitarbeiter(\?.*)?$/, (route) =>
    route.fulfill({ json: [MITARBEITER] })
  );
  await page.route(/\/api\/v1\/arbeitszeitkonto\/.*/, (route) =>
    route.fulfill({ json: AZK_UEBERSICHT })
  );
  await page.route(/\/api\/v1\/urlaubskonten\/.*/, (route) => {
    const anfrage = route.request();
    const { pathname } = new URL(anfrage.url());
    if (anfrage.method() === 'POST') {
      const body = anfrage.postDataJSON() as Record<string, unknown>;
      buchungen.push({ path: pathname, body });
      const original = zeilen.find((b) => pathname.endsWith(`/${b.id}/storno`));
      const heute = new Date().toISOString().slice(0, 10);
      const neu = original
        ? bewegung(`st-${original.id}`, 'storno', -original.betrag, String(body.grund), original.id)
        : bewegung(
            `b-${zeilen.length + 1}`,
            String(body.vorgangsart),
            Number(body.betrag),
            String(body.grund)
          );
      zeilen.push(neu);
      return route.fulfill({ status: 201, json: antwort(neu, heute) });
    }
    if (pathname === `${API}/urlaubskonten/stand`) {
      const status = optionen.standStatus ?? 200;
      // Like the real one, the stand follows the ledger: a correction moves what is left.
      const korrekturen = zeilen.reduce((summe, b) => summe + b.betrag, 0);
      return route.fulfill({
        status,
        json:
          status === 200
            ? {
                ...STAND,
                bewegungen_tage: korrekturen,
                verbleibend_tage: STAND.verbleibend_tage + korrekturen,
              }
            : { detail: 'Stand nicht abrufbar' },
      });
    }
    if (pathname === `${API}/urlaubskonten/bewegungen`) {
      return route.fulfill({ json: zeilen.map((b) => antwort(b, '2026-12-10')) });
    }
    return route.fallback();
  });
  return buchungen;
}

/** Opens the drawer of the only employee and switches to the Urlaubskonto sub-tab. */
export async function oeffneUrlaubskontoTab(page: Page): Promise<void> {
  await page.goto('/mitarbeiter');
  await page.getByRole('button', { name: /^Details \/ (Historie \/ )?Konten/ }).first().click();
  await page.getByRole('button', { name: 'Konten (+/-)' }).click();
  await page.getByRole('button', { name: 'Urlaubskonto (Tage)' }).click();
  await expect(page.getByLabel(/Betrag \(Tage/)).toBeVisible();
}

/** The rendered row of a movement: the one visible at the viewport size. */
export function reihe(page: Page, id: string): Locator {
  return page.locator(`[data-bewegung-id="${id}"]:visible`);
}

export interface Seitenlage {
  /** Rendered parts that get a scrollbar of their own. */
  scrollend: string[];
  /** Rendered parts that reach beyond the edge of the screen. */
  ausserhalb: string[];
}

/** Where the content of `bereich` scrolls sideways or leaves the screen, named. */
export async function messeSeitenlage(page: Page, bereich: string): Promise<Seitenlage> {
  return page.evaluate((selektor) => {
    const root = document.querySelector(selektor) as HTMLElement | null;
    if (!root) throw new Error(`kein Element fuer ${selektor}`);
    const rand = document.documentElement.clientWidth;
    const name = (el: Element): string =>
      `${el.tagName}:${((el as HTMLElement).innerText ?? '').trim().slice(0, 40)}`;
    const teile = Array.from(root.querySelectorAll('*')).filter((el) =>
      (el as HTMLElement).checkVisibility()
    );
    return {
      scrollend: teile
        .filter(
          (el) =>
            el.scrollWidth > el.clientWidth + 1 &&
            ['auto', 'scroll'].includes(getComputedStyle(el).overflowX)
        )
        .map(name),
      ausserhalb: teile
        .filter((el) => {
          const r = el.getBoundingClientRect();
          return r.width > 0 && (r.right > rand + 1 || r.left < -1);
        })
        .map(name),
    };
  }, bereich);
}
