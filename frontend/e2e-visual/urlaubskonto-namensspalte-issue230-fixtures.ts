/**
 * Mock-API und Messhelfer für urlaubskonto-namensspalte-issue230.spec.ts (#230).
 *
 * Dreizehn Konten wie im QA-Audit: der Admin, eine Aktive mit Vertreter- und
 * Eintrittszeile, ein Ehemaliger mit Austrittszeile, ein Konto ohne Stammsatz
 * und neun Kolonnen. Die Liste ist zustandsbehaftet: PATCH ändert das Konto,
 * die folgende Liste zeigt den neuen Stand.
 */
import { expect, type Page } from '@playwright/test';
import {
  ADMIN,
  KOLLISIONEN,
  NEBEN_ANTWORTEN,
  ZEILEN,
  konto,
  matrix,
  stand,
} from './fix-125-urlaubskonto-format-fixtures';

type Zeile = (typeof ZEILEN)[number];

const VERA_ID = '22345678-1234-1234-1234-123456789005';
export const ERIK_KONTO_ID = 'k-003';
export const ZEILEN_ANZAHL = 13;

/** Die vier Zeilen aus #125 in anderer Besetzung, dazu Kolonne 01 bis 09 (#200 bis #208). */
function listeBauen(): Zeile[] {
  const [admin, anna, erik, ohne] = ZEILEN;
  const kolonnen = Array.from({ length: 9 }, (_, i) => ({
    konto: konto(
      `22345678-1234-1234-1234-${String(900 + i).padStart(12, '0')}`,
      `Kolonne ${String(i + 1).padStart(2, '0')}`,
      String(200 + i),
      true,
    ),
    stand: stand(30, 0, 4 + i * 2),
  }));
  return [
    admin,
    { konto: { ...anna.konto, vertreter_id: VERA_ID, eintrittsdatum: '2024-03-01' }, stand: anna.stand },
    erik,
    ohne,
    ...kolonnen,
  ];
}

export interface Server {
  /** Jede API-Anfrage der Seite der Reihe nach. */
  anfragen: { methode: string; pfad: string; body: unknown }[];
}

/** Öffnet /urlaubskonto als Admin im gewählten Farbschema, mit Mock-API. */
export async function seiteOeffnen(
  page: Page,
  farbschema: 'hell' | 'dunkel'
): Promise<Server> {
  const server: Server = { anfragen: [] };
  let konten: Zeile[] = listeBauen();

  await page.emulateMedia({ colorScheme: farbschema === 'dunkel' ? 'dark' : 'light' });
  await page.addInitScript((user) => {
    localStorage.setItem('timestamps_access_token', 'visual-proof-token');
    localStorage.setItem('timestamps_refresh_token', 'visual-proof-refresh');
    localStorage.setItem(
      'auth-storage',
      JSON.stringify({ state: { user, isAuthenticated: true }, version: 0 })
    );
  }, ADMIN);

  await page.route('**/api/v1/**', (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const pfad = url.pathname.replace('/api/v1', '');
    const methode = req.method();
    const body = methode === 'GET' ? undefined : (req.postDataJSON() as Record<string, unknown>);
    server.anfragen.push({ methode, pfad, body });
    const json = (daten: unknown, status = 200, kopf: Record<string, string> = {}) =>
      route.fulfill({ status, contentType: 'application/json', headers: kopf, body: JSON.stringify(daten) });

    if (pfad === '/urlaubskonten/me') return json(konten[0]);
    if (pfad === '/urlaubskonten/kollisionen') return json(KOLLISIONEN);
    if (pfad === '/urlaubskonten/matrix') return json(matrix(url));
    if (pfad === '/urlaubskonten' && methode === 'GET') {
      return json(konten, 200, { 'X-Total-Count': String(konten.length) });
    }
    if (pfad.startsWith('/urlaubskonten/') && methode === 'PATCH') {
      const alt = konten.find((z) => `/urlaubskonten/${z.konto.id}` === pfad);
      if (!alt) return json({ detail: 'Urlaubskonto nicht gefunden' }, 404);
      const anspruch = Number(body.jahresanspruch_tage);
      const neu: Zeile = {
        konto: { ...alt.konto, ...body },
        stand: {
          ...alt.stand,
          jahresanspruch_tage: anspruch,
          anspruch_anteilig_tage: anspruch,
          verbleibend_tage:
            anspruch + alt.stand.uebertrag_tage + alt.stand.bewegungen_tage - alt.stand.verbraucht_tage,
          gesamtkontingent_tage: anspruch + alt.stand.uebertrag_tage,
        },
      };
      konten = konten.map((z) => (z.konto.id === neu.konto.id ? neu : z));
      return json(neu);
    }
    if (pfad === '/kalender/mitarbeiter') {
      return json([{ id: VERA_ID, name: 'Vera Vertreterin', kolonne_id: null }]);
    }
    if (pfad === '/auth/me') return json(ADMIN);
    return json(pfad in NEBEN_ANTWORTEN ? NEBEN_ANTWORTEN[pfad] : []);
  });

  await page.goto('/urlaubskonto');
  await expect(page.getByRole('heading', { name: /Urlaubskonten aller Mitarbeiter/ })).toBeVisible();
  await expect(page.getByTestId('urlaubskonten-admin-scroll').locator('tbody tr')).toHaveCount(
    ZEILEN_ANZAHL
  );
  return server;
}

/** Lage der Kontenliste, gemessen an der Zeile des genannten Mitarbeiters. */
export interface Lage {
  scrollLeft: number;
  scrollTop: number;
  scrollWidth: number;
  clientWidth: number;
  /** Breite der Namenszelle und einer Wertezelle (Anspruch). */
  nameBreite: number;
  wertBreite: number;
  /** Scrollbreite abzüglich Namensspalte: der Raum, in dem die Werte lesbar sind. */
  freieBreite: number;
  /** Namenszelle der Zeile steht an der linken Kante des Scrollbereichs. */
  klebt: boolean;
  /** Name der Zeile ist lesbar: im Bild und von nichts verdeckt. */
  nameSichtbar: boolean;
  /** Zeilen, deren Name im Bild liegt, und davon die unversehrten. */
  zeilenImBild: number;
  namenFrei: number;
  /** Kopfzelle „Mitarbeiter“ liegt frei, kein Zeileninhalt darüber. */
  kopfFrei: boolean;
  /** Berechneter Hintergrund der Namenszelle: Farbe und Bild (Tönung). */
  nameHintergrund: { farbe: string; bild: string };
  /** „Bearbeiten“ der Zeile: Kanten im Viewport und Erreichbarkeit. */
  button: { left: number; right: number };
  treffbar: boolean;
}

/** Misst die Kontenliste im DOM: Namenszelle, Kopf, Knopf und was darüber liegt. */
export async function messe(page: Page, name: string): Promise<Lage> {
  return page.evaluate((name) => {
    const lauf = document.querySelector<HTMLElement>('[data-testid="urlaubskonten-admin-scroll"]');
    if (!lauf) throw new Error('Scrollbereich der Kontenliste fehlt');
    const zeilen = [...lauf.querySelectorAll<HTMLElement>('tbody tr')];
    const zeile = zeilen.find((tr) => tr.textContent?.includes(name));
    if (!zeile) throw new Error(`Zeile ${name} fehlt`);
    const box = lauf.getBoundingClientRect();
    const runden = (n: number) => Math.round(n * 10) / 10;
    const kante = (el: Element) => {
      const r = el.getBoundingClientRect();
      return { left: runden(r.left), right: runden(r.right) };
    };

    // Sichtbar ist der Bereich unter dem klebenden Kopf und über der Navigation am Fuß.
    const kopf = lauf.querySelector<HTMLElement>('thead th');
    const navBox = document.querySelector('.zr-landscape-bottom-nav')?.getBoundingClientRect();
    const von = Math.max(box.top, kopf?.getBoundingClientRect().bottom ?? box.top, 0);
    const bis = Math.min(
      navBox && navBox.height > 0 ? Math.min(box.bottom, navBox.top) : box.bottom,
      window.innerHeight,
    );

    /** Liegt an der Stelle, wo der Name beginnt, genau diese Zelle? */
    const namePunkt = (zelle: HTMLElement) => {
      const text = zelle.querySelector('.font-medium');
      if (!text) return null;
      const r = text.getBoundingClientRect();
      return { x: r.left + 6, y: r.top + r.height / 2 };
    };
    const frei = (zelle: HTMLElement, punkt: { x: number; y: number }) =>
      punkt.x >= box.left &&
      punkt.x <= box.right &&
      punkt.y >= von &&
      punkt.y <= bis &&
      zelle.contains(document.elementFromPoint(punkt.x, punkt.y));

    let zeilenImBild = 0;
    let namenFrei = 0;
    for (const tr of zeilen) {
      const zelle = tr.querySelector<HTMLElement>('td');
      const punkt = zelle ? namePunkt(zelle) : null;
      if (!zelle || !punkt || punkt.y < von || punkt.y > bis) continue;
      zeilenImBild += 1;
      if (frei(zelle, punkt)) namenFrei += 1;
    }

    const namensZelle = zeile.querySelector<HTMLElement>('td');
    const werteZelle = zeile.querySelectorAll<HTMLElement>('td')[1];
    const button = zeile.querySelector<HTMLButtonElement>('button');
    if (!namensZelle || !werteZelle || !kopf || !button) {
      throw new Error('Zeile ohne Namenszelle, Wertezelle, Kopf oder Knopf');
    }
    const nameRect = namensZelle.getBoundingClientRect();
    const kopfRect = kopf.getBoundingClientRect();
    const mitte = (r: DOMRect) => ({ x: r.left + r.width / 2, y: r.top + r.height / 2 });
    /** Liegt an diesem Punkt genau das Element (oder sein Inhalt)? */
    const auf = (el: Element, punkt: { x: number; y: number }) =>
      el.contains(document.elementFromPoint(punkt.x, punkt.y));
    const namePunktZeile = namePunkt(namensZelle);
    const stil = getComputedStyle(namensZelle);

    return {
      scrollLeft: Math.round(lauf.scrollLeft),
      scrollTop: Math.round(lauf.scrollTop),
      scrollWidth: lauf.scrollWidth,
      clientWidth: lauf.clientWidth,
      nameBreite: runden(nameRect.width),
      wertBreite: runden(werteZelle.getBoundingClientRect().width),
      freieBreite: runden(box.width - nameRect.width),
      klebt: Math.abs(nameRect.left - box.left) <= 1,
      nameSichtbar: !!namePunktZeile && frei(namensZelle, namePunktZeile),
      zeilenImBild,
      namenFrei,
      kopfFrei: auf(kopf, { x: kopfRect.left + 12, y: kopfRect.top + kopfRect.height / 2 }),
      nameHintergrund: { farbe: stil.backgroundColor, bild: stil.backgroundImage },
      button: kante(button),
      treffbar: auf(button, mitte(button.getBoundingClientRect())),
    };
  }, name);
}
