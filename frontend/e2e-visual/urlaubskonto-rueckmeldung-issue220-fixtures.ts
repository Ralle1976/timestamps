/**
 * #220 helpers: scroll positions an admin really stands in over a long list,
 * and where an element stands – relative to the viewport, the fixed navigation
 * and the focus. Used by urlaubskonto-rueckmeldung-issue220.spec.ts.
 */
import { expect, type Locator, type Page } from '@playwright/test';
import { appOeffnen, type Server } from './urlaubskonto-speichern-issue223-fixtures';
import { KONTEN_GESAMT, PERSONEN, kontenLang } from './urlaubskonto-rueckmeldung-issue220-daten';

const KONTEN = 'section[aria-labelledby="konten-heading"]';

export interface Lage {
  oben: number;
  unten: number;
  /** Lower end of what an admin can see: the viewport or the top of the navigation. */
  sichtbarBis: number;
  /** Another element than the target (or its child) lies over its centre. */
  verdeckt: string | null;
  /** The focus stands on the target, inside it or on the element around it – the page itself does not count. */
  fokus: boolean;
  /** data-testid, aria-label or text of the element that has the focus. */
  fokusName: string;
}

export async function seiteMitLangerListe(page: Page): Promise<Server> {
  const server = await appOeffnen(page, { konten: kontenLang(), personen: PERSONEN });
  await expect(page.locator(`${KONTEN} tbody tr`)).toHaveCount(KONTEN_GESAMT);
  return server;
}

/** The page is not moved for the measurement. */
export async function lageMessen(ziel: Locator): Promise<Lage> {
  return ziel.evaluate((el) => {
    const r = el.getBoundingClientRect();
    const nav = Array.from(document.querySelectorAll('[data-testid="mobile-bottom-nav"]')).find(
      (n) => getComputedStyle(n).display !== 'none'
    );
    const innen = (v: number, max: number) => Math.min(Math.max(v, 1), max - 2);
    const vorne = document.elementFromPoint(
      innen(r.left + r.width / 2, document.documentElement.clientWidth),
      innen(r.top + r.height / 2, window.innerHeight)
    );
    const name = (k: Element | null): string =>
      k instanceof HTMLElement
        ? (k.getAttribute('data-testid') ??
          k.getAttribute('aria-label') ??
          (k.textContent ?? '').trim().slice(0, 40))
        : '';
    const aktiv = document.activeElement;
    const hatFokus =
      aktiv !== null &&
      aktiv !== document.body &&
      aktiv !== document.documentElement &&
      (el.contains(aktiv) || aktiv.contains(el));
    return {
      oben: r.top,
      unten: r.bottom,
      sichtbarBis: nav
        ? Math.min(nav.getBoundingClientRect().top, window.innerHeight)
        : window.innerHeight,
      verdeckt: vorne && vorne !== el && !el.contains(vorne) ? name(vorne) : null,
      fokus: hatFokus,
      fokusName: name(aktiv),
    };
  });
}

export function imBild(lage: Lage, was: string): void {
  expect(lage.oben, `${was}: beginnt im sichtbaren Bereich`).toBeGreaterThanOrEqual(0);
  expect(
    lage.unten,
    `${was}: endet im sichtbaren Bereich, oberhalb der Navigation`
  ).toBeLessThanOrEqual(lage.sichtbarBis);
  expect(lage.verdeckt, `${was}: nichts verdeckt die Mitte`).toBeNull();
}

export async function pruefeImBild(ziel: Locator, was: string): Promise<Lage> {
  const lage = await lageMessen(ziel);
  imBild(lage, was);
  return lage;
}

/**
 * A window short enough for the head of the create form to leave the view:
 * 1440 × 400 on the desktop, where the 900 px window ends below that form.
 */
export async function kurzesFenster(page: Page, projekt: string): Promise<void> {
  if (projekt === 'desktop') await page.setViewportSize({ width: 1440, height: 400 });
}

/**
 * Scrolls on past the form, as an admin does on the way to its last fields:
 * its head has left the visible area, the last 190 px stand at the top.
 */
export async function amFormularVorbeiScrollen(form: Locator): Promise<void> {
  await form.evaluate((el) => {
    const r = el.getBoundingClientRect();
    window.scrollBy(0, r.top + r.height - 190);
  });
}

/** Precondition for a submit from below: the head of the form is out of view. */
export async function kopfAusDemBild(form: Locator): Promise<void> {
  const kopf = await lageMessen(form.getByRole('heading'));
  expect(kopf.unten, 'Ausgangslage: der Kopf des Formulars steht außerhalb des Bildes').toBeLessThan(0);
}
