/**
 * Layout checks of the open QuickStampDial: boxes of points, gear, labels and the
 * rest-period note, their geometry, and the proof screenshots (#94).
 */
import { expect, type Page } from '@playwright/test';
import { DESKTOP, SHOT_DIR, SMARTPHONE } from './quickStampDial';

interface Box {
  id: string;
  x: number;
  y: number;
  w: number;
  h: number;
  /** Point a label belongs to; absent for points, the gear and the rest-period note. */
  labelVon?: string;
}

/** Boxes of everything the open dial renders: points, gear, rest-period note, labels. */
export const leseBoxen = (page: Page): Promise<Box[]> =>
  page.locator('[data-testid="quick-stamp-dial"]').evaluate((root) => {
    const box = (el: Element, id: string, labelVon?: string | null): Box => {
      const r = el.getBoundingClientRect();
      return { id, x: r.x, y: r.y, w: r.width, h: r.height, labelVon: labelVon ?? undefined };
    };
    const testId = (el: Element) => el.getAttribute('data-testid') ?? '';
    const tasten = [
      ...root.querySelectorAll('[role="menuitem"], [data-testid="dial-customize-btn"]'),
    ].map((el) => box(el, testId(el)));
    const hinweis = root.querySelector('[data-testid="dial-ruhezeit-hinweis"]');
    const labels = [...root.querySelectorAll('[role="menuitem"] > span')].map((el) => {
      const von = testId(el.parentElement ?? el);
      return box(el, `${von}-label`, von);
    });
    return [...tasten, ...(hinweis ? [box(hinweis, 'ruhezeit-hinweis')] : []), ...labels];
  });

const umriss = (b: Box): string =>
  `${b.id} x ${Math.round(b.x)}–${Math.round(b.x + b.w)} y ${Math.round(b.y)}–${Math.round(b.y + b.h)}`;

const ueberlappt = (a: Box, b: Box): boolean =>
  a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

/** Touch size, viewport containment and pairwise non-overlap of the open dial. */
export async function assertDialGeometry(page: Page, label: string): Promise<void> {
  const boxen = await leseBoxen(page);
  const tasten = boxen.filter((b) => !b.labelVon && b.id !== 'ruhezeit-hinweis');
  expect(tasten.length, `${label}: Kreis-Aktionen`).toBeGreaterThan(1);
  const { width: vw, height: vh } = page.viewportSize()!;
  for (const b of boxen) {
    expect(b.x, `${label}: ${b.id} links`).toBeGreaterThanOrEqual(0);
    expect(b.y, `${label}: ${b.id} oben`).toBeGreaterThanOrEqual(0);
    expect(b.x + b.w, `${label}: ${b.id} rechts`).toBeLessThanOrEqual(vw);
    expect(b.y + b.h, `${label}: ${b.id} unten`).toBeLessThanOrEqual(vh);
  }
  for (const t of tasten) {
    expect(t.w, `${label}: ${t.id} Tippfläche`).toBeGreaterThanOrEqual(44);
    expect(t.h, `${label}: ${t.id} Tippfläche`).toBeGreaterThanOrEqual(44);
  }
  for (const [i, a] of boxen.entries()) {
    for (const b of boxen.slice(i + 1)) {
      // A label sits on its own point (below it in the arc, inside it in the dock).
      if (a.labelVon === b.id || b.labelVon === a.id) continue;
      expect(ueberlappt(a, b), `${label}: ${umriss(a)} überlappt ${umriss(b)}`).toBe(false);
    }
  }
}

/** Waits until the dial stops moving: points glide 150 ms into place after a viewport change. */
export async function warteBisDerKreisSteht(page: Page): Promise<void> {
  let vorige = '';
  await expect
    .poll(
      async () => {
        const aktuell = JSON.stringify(await leseBoxen(page));
        const steht = aktuell === vorige;
        vorige = aktuell;
        return steht;
      },
      { intervals: [80], timeout: 3000 }
    ).toBe(true);
}

/** Screenshot of the open dial on desktop and smartphone, layout checked on both. */
export async function beweisbild(page: Page, name: string): Promise<void> {
  for (const [geraet, groesse] of [
    ['desktop', DESKTOP],
    ['mobil', SMARTPHONE],
  ] as const) {
    await page.setViewportSize(groesse);
    await warteBisDerKreisSteht(page);
    await assertDialGeometry(page, `${name}-${geraet}`);
    await page.screenshot({ path: `${SHOT_DIR}/qa94-kreis-${name}-${geraet}.png` });
  }
  await page.setViewportSize(DESKTOP);
}
