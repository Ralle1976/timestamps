/**
 * #214 – the collision list showed a person's id, set in bold, as her name.
 *
 * Guided route, as a user takes it: /urlaubskonto (Zeitraum prüfen) and the
 * approval panel on /antraege (Team-Kollisionen). Per surface once light and
 * once dark, on desktop and on a phone.
 *
 * The app runs as Vite dev server. The answers come from
 * urlaubskonto-kollision-issue214-fixtures.ts – or, with TIMESTAMPS_E2E_TOKEN,
 * from the real backend itself.
 */
import { test, expect, type Locator, type Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import {
  KOLLEGE_NAME,
  NAME_OHNE_STAMMSATZ,
  FREMDNAME,
  appOeffnen,
  zellenMaengel,
  type Server,
} from './urlaubskonto-kollision-issue214-fixtures';
import { seitenUeberlauf, textMessen, type Textmass } from './textmessung';

const AUSGABE = path.join(process.cwd(), 'visual-proof', 'qa-214-urlaubskonto-kollision-kennung');
const ABSCHNITT = 'section[aria-labelledby="kollision-heading"]';
const KASTEN = 'approval-kollisionen-box';
const ZEITRAUM = { von: '2026-07-06', bis: '2026-07-10' };
/** A UUID, as the backend named a person whose master is not in the tenant. */
const KENNUNG = /[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}/i;
/** Sorted by start and name, as the service sorts. */
const ERWARTETE_NAMEN = [KOLLEGE_NAME, NAME_OHNE_STAMMSATZ];

const FARBSCHEMEN = ['hell', 'dunkel'] as const;
type Farbschema = (typeof FARBSCHEMEN)[number];

async function foto(ziel: Locator, name: string): Promise<void> {
  fs.mkdirSync(AUSGABE, { recursive: true });
  // Centred: aligned to the lower edge, the fixed navigation of a phone would
  // lie over the last row of the picture.
  await ziel.evaluate((el) => el.scrollIntoView({ block: 'center', inline: 'nearest' }));
  await ziel.screenshot({ path: path.join(AUSGABE, `${name}.png`) });
}

/** Desktop: the default and the narrowest three-column width. Mobile: Pixel 7 and a 390 px phone. */
function breiten(projekt: string): number[][] {
  return projekt === 'mobil'
    ? [[412, 915], [390, 844]]
    : [[1440, 900], [1024, 768]];
}

/** The collision names of a recorded answer (the list itself or the Prüf-Kontext around it). */
function namenAus(antwort: unknown): string[] {
  const kollisionen = Array.isArray(antwort)
    ? antwort
    : (antwort as { kollisionen: { name: string }[] }).kollisionen;
  return kollisionen.map((k) => k.name);
}

/**
 * Proves one surface: the names in order and in bold, no id in the list,
 * the entries unclipped and the names legible at every width. The photo of
 * the state as it is comes first, so that a failing run leaves its picture.
 */
async function nachweis(
  page: Page,
  server: Server,
  projekt: string,
  farbe: Farbschema,
  schritt: string,
  liste: Locator,
  rahmen: Locator,
): Promise<void> {
  const datei = `${projekt}-${farbe}-${schritt}`;
  const namen = liste.locator('li > span:first-child');
  await expect(liste).toBeVisible();
  await foto(rahmen, datei);

  // The backend first: the route answers the reason, never the id and never
  // the name only the other tenant knows.
  if (server.live) {
    const antworten = Object.entries(server.antworten);
    expect(antworten, 'Mitschnitt der Route').toHaveLength(1);
    const [route, antwort] = antworten[0];
    expect(namenAus(antwort), route).toEqual(ERWARTETE_NAMEN);
    expect(JSON.stringify(antwort), route).not.toContain(FREMDNAME);
    fs.writeFileSync(path.join(AUSGABE, `live-mitschnitt-${datei}.json`), JSON.stringify(antwort, null, 2));
  }

  expect(await namen.allInnerTexts()).toEqual(ERWARTETE_NAMEN);
  expect(await liste.innerText()).not.toMatch(KENNUNG);
  // Both surfaces set the name in bold – an id would stand out as a name.
  const fett = await namen.evaluateAll((elemente) =>
    elemente.map((el) => Number(getComputedStyle(el).fontWeight) >= 500),
  );
  expect(fett).toEqual(ERWARTETE_NAMEN.map(() => true));

  const breitenBericht: Record<string, { seitenUeberlauf: number; maengel: string[]; namen: Record<string, Textmass> }> = {};
  for (const [breite, hoehe] of breiten(projekt)) {
    await page.setViewportSize({ width: breite, height: hoehe });
    const masse: Record<string, Textmass> = {};
    for (const [i, name] of ERWARTETE_NAMEN.entries()) {
      masse[name] = await textMessen(namen.nth(i));
      expect(masse[name].kontrast, `${breite}px: Kontrast von „${name}“`).toBeGreaterThanOrEqual(4.5);
      expect(masse[name].verdeckt, `${breite}px: „${name}“ verdeckt`).toBeNull();
    }
    const maengel = await zellenMaengel(liste);
    const ueberlauf = await seitenUeberlauf(page);
    expect(maengel, `${breite}px: Einträge seitlich abgeschnitten`).toEqual([]);
    expect(ueberlauf, `${breite}px: Seite breiter als der Bildschirm`).toBeLessThanOrEqual(1);
    breitenBericht[`${breite}px`] = { seitenUeberlauf: ueberlauf, maengel, namen: masse };
    await foto(rahmen, `${datei}-${breite}`);
  }

  fs.writeFileSync(
    path.join(AUSGABE, `bericht-${datei}.json`),
    JSON.stringify({ live: server.live, fett, breiten: breitenBericht }, null, 2),
  );
}

test.describe('#214 Kollisionsliste nennt den Grund statt der Kennung', () => {
  for (const farbe of FARBSCHEMEN) {
    test(`${farbe}: Zeitraum-Prüfung auf /urlaubskonto`, async ({ page }, testInfo) => {
      const projekt = testInfo.project.name;
      const server = await appOeffnen(page, '/urlaubskonto', farbe);
      const abschnitt = page.locator(ABSCHNITT);

      await abschnitt.getByLabel('Von', { exact: true }).fill(ZEITRAUM.von);
      await abschnitt.getByLabel('Bis', { exact: true }).fill(ZEITRAUM.bis);
      await abschnitt.getByRole('button', { name: 'Zeitraum prüfen' }).click();

      await nachweis(page, server, projekt, farbe, '1-zeitraum-pruefung', abschnitt.getByRole('list'), abschnitt);
    });

    test(`${farbe}: Team-Kollisionen im Prüf-Panel`, async ({ page }, testInfo) => {
      const projekt = testInfo.project.name;
      const server = await appOeffnen(page, '/antraege', farbe);
      const kasten = page.getByTestId(KASTEN);

      await expect(kasten).toContainText(`Team-Kollisionen (${ERWARTETE_NAMEN.length})`, { timeout: 25_000 });
      await nachweis(
        page,
        server,
        projekt,
        farbe,
        '2-pruef-panel',
        kasten.getByRole('list'),
        page.getByTestId('approval-context-card'),
      );
    });
  }
});
