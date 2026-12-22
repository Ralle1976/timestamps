/**
 * E2E- & Visual-Proof-Test für GitHub Issue #230: „Urlaubskonto-Verwaltung:
 * Namensspalte klebt auf dem Smartphone nicht, „Bearbeiten“ erscheint ohne Namen“
 *
 * Misst die Kontenliste auf /urlaubskonto (Desktop und Smartphone, hell und
 * dunkel) und geht den Ablauf bis zum Ende: Tabelle nach rechts scrollen, in der
 * Zeile eines Ehemaligen „Bearbeiten“ drücken, Anspruch ändern, speichern und den
 * neuen Stand in der Zeile lesen – der Name muss dabei lesbar bleiben. Dazu
 * senkrecht scrollen und ein schmales Telefon. Messhelfer und Mock-API:
 * urlaubskonto-namensspalte-issue230-fixtures.ts
 */
import { test, expect, type Locator, type Page } from '@playwright/test';
import path from 'node:path';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import {
  ERIK_KONTO_ID,
  messe,
  seiteOeffnen,
  type Lage,
} from './urlaubskonto-namensspalte-issue230-fixtures';

const AUSGABE = path.join(process.cwd(), 'visual-proof', 'qa-230-namensspalte');
const ABSCHNITT = 'section[aria-labelledby="konten-heading"]';
const ZIEL = 'Erik Ehemalig';

function datei(name: string): string {
  mkdirSync(AUSGABE, { recursive: true });
  return path.join(AUSGABE, name);
}

/** Messwerte je Schritt für den QA-Bericht (ein JSON je Gerät und Farbschema). */
function bericht(name: string, inhalt: unknown, schritt: string): void {
  const pfad = datei(`bericht-${name}.json`);
  const alt: Record<string, unknown> = existsSync(pfad) ? JSON.parse(readFileSync(pfad, 'utf8')) : {};
  writeFileSync(pfad, JSON.stringify({ ...alt, [schritt]: inhalt }, null, 1));
}

/** Den Zielbereich mittig ins Bild scrollen und den Bildschirm aufnehmen. */
async function foto(page: Page, ziel: Locator, name: string): Promise<void> {
  await ziel.evaluate((el) => el.scrollIntoView({ block: 'center' }));
  await page.screenshot({ path: datei(name) });
}

/** Der Zustand, den #230 verlangt: der Name klebt, ist lesbar und niemand liegt darüber. */
function erwarteKlebendenNamen(lage: Lage, schritt: string): void {
  expect(lage.klebt, `${schritt}: Namenszelle an der linken Kante`).toBe(true);
  expect(lage.zeilenImBild, `${schritt}: Zeilen im Bild`).toBeGreaterThan(0);
  expect(lage.namenFrei, `${schritt}: jede Zeile im Bild zeigt ihren Namen`).toBe(
    lage.zeilenImBild,
  );
  expect(lage.kopfFrei, `${schritt}: Kopfzelle „Mitarbeiter“ liegt frei`).toBe(true);
  expect(lage.freieBreite, `${schritt}: neben dem Namen ist eine Wertespalte lesbar`).toBeGreaterThanOrEqual(
    lage.wertBreite,
  );
}

for (const schema of ['hell', 'dunkel'] as const) {
  test.describe(`${schema}`, () => {
    test('Nach rechts scrollen, Ehemaligen bearbeiten, speichern: der Name bleibt lesbar', async ({
      page,
    }, testInfo) => {
      const name = `${testInfo.project.name}-${schema}`;
      const smartphone = testInfo.project.name === 'mobil';
      const server = await seiteOeffnen(page, schema);
      const lauf = page.getByTestId('urlaubskonten-admin-scroll');
      const zeile = page.locator(`${ABSCHNITT} tbody tr`).filter({ hasText: ZIEL });
      // Die Messung trifft Punkte im Bild: die Liste steht dafür mittig.
      const messen = async () => {
        await lauf.evaluate((el) => el.scrollIntoView({ block: 'center' }));
        return messe(page, ZIEL);
      };

      const links = await messen();
      await foto(page, lauf, `${name}-1-tabelle-links.png`);

      // Nach rechts, bis „Bearbeiten“ der Zeile erreichbar ist.
      await lauf.evaluate((el) => {
        el.scrollLeft = el.scrollWidth;
      });
      const rechts = await messen();
      await foto(page, lauf, `${name}-2-tabelle-rechts.png`);

      // Der Knopf öffnet das Formular dieser Zeile – der Name dazu steht links.
      await zeile.getByRole('button', { name: `Urlaubskonto von ${ZIEL} bearbeiten` }).click();
      const formular = page.getByTestId('urlaubskonto-edit-form');
      await expect(formular.getByRole('heading', { name: `Konto bearbeiten: ${ZIEL} (2026)` })).toBeVisible();
      const bearbeiten = await messen();
      await foto(page, lauf, `${name}-3-tabelle-bearbeiten.png`);
      await foto(page, formular, `${name}-4-formular.png`);

      // Anspruch 20 → 24 Tage, speichern: Meldung, Formular schließt, Zeile zeigt den neuen Stand.
      await formular.getByLabel('Jahresanspruch (Tage) *').fill('24');
      await formular.getByRole('button', { name: 'Änderungen speichern' }).click();
      await expect(page.getByTestId('urlaubskonto-erfolg')).toContainText(
        `Urlaubskonto für ${ZIEL} (2026) gespeichert.`,
      );
      await expect(formular).toHaveCount(0);
      await expect(zeile.locator('td').nth(1)).toHaveText('24,0 Tage');
      const gespeichert = await messen();
      await foto(page, lauf, `${name}-5-tabelle-gespeichert.png`);

      // Erst der Bericht, dann die Prüfung: so bleibt der Vorher-Stand belegbar.
      bericht(
        name,
        {
          vorher: links,
          nachRechts: rechts,
          bearbeiten,
          gespeichert,
          patch: server.anfragen.find((a) => a.methode === 'PATCH'),
        },
        'workflow',
      );

      erwarteKlebendenNamen(links, 'links');
      expect(rechts.scrollWidth > rechts.clientWidth, 'Tabelle scrollt waagerecht').toBe(smartphone);
      expect(rechts.scrollLeft > 0, 'nach rechts gescrollt').toBe(smartphone);
      expect(rechts.treffbar, '„Bearbeiten“ ist erreichbar').toBe(true);
      erwarteKlebendenNamen(rechts, 'nach rechts');

      expect(bearbeiten.nameSichtbar, 'im Bearbeitungszustand: Name lesbar').toBe(true);
      expect(bearbeiten.nameHintergrund.farbe, 'Name: deckende Fläche').toMatch(/^rgb\(/);
      expect(bearbeiten.nameHintergrund.bild, 'Name: Tönung der Zeile im Bearbeitungszustand').not.toBe(
        'none',
      );
      expect(server.anfragen.find((a) => a.methode === 'PATCH')?.pfad).toBe(
        `/urlaubskonten/${ERIK_KONTO_ID}`,
      );

      erwarteKlebendenNamen(gespeichert, 'gespeichert');
      expect(gespeichert.nameHintergrund.bild, 'Tönung nach dem Speichern weg').toBe('none');
    });

    test('Senkrecht scrollen: der Kopf bleibt über den klebenden Namen', async ({ page }, testInfo) => {
      const name = `${testInfo.project.name}-${schema}`;
      await seiteOeffnen(page, schema);
      const lauf = page.getByTestId('urlaubskonten-admin-scroll');
      const messen = async () => {
        await lauf.evaluate((el) => el.scrollIntoView({ block: 'center' }));
        return messe(page, ZIEL);
      };

      await lauf.evaluate((el) => {
        el.scrollLeft = el.scrollWidth;
        el.scrollTop = el.scrollHeight;
      });
      const unten = await messen();
      await foto(page, lauf, `${name}-6-tabelle-senkrecht.png`);

      await lauf.evaluate((el) => {
        el.scrollLeft = 0;
        el.scrollTop = 0;
      });
      const zurueck = await messen();
      bericht(name, { unten, zurueck }, 'senkrecht');

      expect(unten.scrollTop, 'Liste ist senkrecht gescrollt').toBeGreaterThan(0);
      erwarteKlebendenNamen(unten, 'unten');
      erwarteKlebendenNamen(zurueck, 'zurück nach links');
      expect(zurueck.nameSichtbar, 'zurück nach links: Name lesbar').toBe(true);
    });

    test.describe('360 px', () => {
      // Viewport als Context-Option statt setViewportSize: läuft in jeder Engine.
      test.use({ viewport: { width: 360, height: 740 } });

      test('Schmales Telefon (360 px): der Name lässt der Wertezelle Platz', async (
        { page },
        testInfo,
      ) => {
        test.skip(testInfo.project.name !== 'mobil', 'nur das Smartphone scrollt waagerecht');
        const name = `mobil-360-${schema}`;
        await seiteOeffnen(page, schema);
        const lauf = page.getByTestId('urlaubskonten-admin-scroll');
        const messen = async () => {
          await lauf.evaluate((el) => el.scrollIntoView({ block: 'center' }));
          return messe(page, ZIEL);
        };

        const links = await messen();
        await foto(page, lauf, `${name}-7-tabelle-links.png`);
        await lauf.evaluate((el) => {
          el.scrollLeft = el.scrollWidth;
        });
        const rechts = await messen();
        await foto(page, lauf, `${name}-8-tabelle-rechts.png`);
        bericht(name, { vorher: links, nachRechts: rechts }, 'schmal');

        erwarteKlebendenNamen(links, 'schmal, links');
        erwarteKlebendenNamen(rechts, 'schmal, nach rechts');
        expect(rechts.treffbar, 'schmal: „Bearbeiten“ ist erreichbar').toBe(true);
      });
    });
  });
}
