/**
 * Gemeinsame Helfer der Planer-2.0-Specs: Planer öffnen, Screenshot,
 * Dunkelmodus. Die API kommt aus dem zustandsbehafteten Mock
 * (ms14-api-fixtures.ts) — was bestätigt wurde, steht danach in der Tafel.
 */
import { expect, type Page } from '@playwright/test';
import path from 'node:path';
import { mockApi, setupAuth, type MockAntworten, type PlanerStand } from './ms14-api-fixtures';

const AUSGABE = path.join(process.cwd(), 'visual-proof');

export const leiste = (page: Page) => page.getByTestId('planer-aktionsleiste');

export async function wartenAufUebergaenge(page: Page) {
  await page.evaluate(async () => {
    const laufende = document.getAnimations().filter((a) => {
      if (a.playState !== 'running') return false;
      const timing = a.effect?.getComputedTiming();
      return !timing || (Number.isFinite(timing.iterations) && Number.isFinite(Number(timing.endTime ?? 0)));
    });
    if (laufende.length > 0) {
      await Promise.allSettled(laufende.map((a) => a.finished));
    }
  });
}

export async function zeigeMobileTafel(page: Page) {
  await expect(page.getByTestId('planer-workbench')).toBeVisible();
  const tab = page.getByTestId('planer-mobile-ansicht-tafel');
  if (await tab.isVisible()) {
    await tab.click();
    await wartenAufUebergaenge(page);
  }
}

export async function oeffnen(
  page: Page, leitfaden: 'offen' | 'zu' = 'zu', antworten: MockAntworten = {},
): Promise<PlanerStand> {
  await setupAuth(page, leitfaden);
  const stand = await mockApi(page, antworten);
  await page.goto('/planer');
  await expect(page.getByRole('heading', { name: /Ressourcenplaner/ })).toBeVisible();
  await zeigeMobileTafel(page);
  await expect(page.getByTestId('planer-tafel').getByText('Anna Schmitt')).toBeVisible();
  return stand;
}

export async function schuss(page: Page, name: string, project: string) {
  await page.screenshot({ path: path.join(AUSGABE, `planer2-${name}-${project}.png`), scale: 'css' });
}

/** Dunkelmodus wird beim Start gelesen — deshalb neu laden; Horizont und Filter bleiben gespeichert. */
export async function dunkel(page: Page) {
  const tafel = page.getByTestId('planer-tafel');
  const vorher = await tafel.evaluate((el) => getComputedStyle(el).backgroundColor);
  await page.addInitScript(() => localStorage.setItem('timestamps_color_mode', 'dark'));
  await page.reload();
  await zeigeMobileTafel(page);
  await expect(tafel.getByText('Anna Schmitt')).toBeVisible();
  await wartenAufUebergaenge(page);
  expect(await tafel.evaluate((el) => getComputedStyle(el).backgroundColor), 'Dunkelmodus ist aktiv').not.toBe(vorher);
}
