/**
 * Nachweis-Helfer für den Ablauf zu #237: Fotos und Messbericht unter
 * visual-proof/qa-237-auth-sitzungspruefung. OmniParser ist auf diesem Runner
 * nicht vorhanden; die Fotos werden per read_file geprüft, die Messwerte (Lage
 * im Viewport, Verdeckung, Knopfhöhe, Kontrast, Seitenüberlauf) landen im
 * Bericht.
 */
import { expect, type Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { kontrastVerstoesse } from './kontrast-audit';
import { imBild, lageMessen } from './urlaubskonto-rueckmeldung-issue220-fixtures';

export const AUSGABE = path.join(process.cwd(), 'visual-proof', 'qa-237-auth-sitzungspruefung');
export const HINWEIS = '[data-testid="sitzungspruefung-hinweis"]';
export const ERNEUT = 'Erneut versuchen';

/** Foto dessen, was nach einem Schritt im Fenster steht – ohne selbst zu scrollen. */
export async function foto(page: Page, projekt: string, name: string): Promise<void> {
  fs.mkdirSync(AUSGABE, { recursive: true });
  await page.mouse.move(0, 0);
  await page.screenshot({
    path: path.join(AUSGABE, `${projekt}-${name}.png`),
    animations: 'disabled',
  });
}

/** Messwerte je Schritt für den QA-Bericht (ein JSON pro Projekt). */
export function bericht(projekt: string, name: string, inhalt: unknown): void {
  fs.mkdirSync(AUSGABE, { recursive: true });
  const datei = path.join(AUSGABE, `bericht-${projekt}.json`);
  const alt: Record<string, unknown> = fs.existsSync(datei)
    ? JSON.parse(fs.readFileSync(datei, 'utf8'))
    : {};
  fs.writeFileSync(datei, JSON.stringify({ ...alt, [name]: inhalt }, null, 2));
}

/** Mobil wie am Abend getestet: dunkles Farbschema. */
export async function farbschema(page: Page, projekt: string): Promise<void> {
  await page.emulateMedia({ colorScheme: projekt === 'mobil' ? 'dark' : 'light' });
}

/**
 * Der Hinweis steht vollständig im Bild, nichts verdeckt ihn, sein Knopf ist
 * mindestens 44 px hoch und treffbar, die Texte haben WCAG-Kontrast und die
 * Seite läuft seitlich nicht über.
 */
export async function hinweisPruefen(
  page: Page,
  projekt: string,
  name: string
): Promise<Record<string, unknown>> {
  const hinweis = page.locator(HINWEIS);
  const knopf = hinweis.getByRole('button', { name: ERNEUT });
  const karte = await lageMessen(hinweis);
  imBild(karte, 'Hinweis');
  const lage = await lageMessen(knopf);
  imBild(lage, 'Knopf „Erneut versuchen“');
  const knopfHoehe = await knopf.evaluate((el) => el.getBoundingClientRect().height);
  expect(knopfHoehe, 'Knopf „Erneut versuchen“: Touch-Ziel >= 44 px').toBeGreaterThanOrEqual(44);
  const kontrast = await kontrastVerstoesse(page, HINWEIS);
  expect(kontrast, 'WCAG-Kontrast im Hinweis').toEqual([]);
  const seitenUeberlauf = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth
  );
  expect(seitenUeberlauf, 'kein seitlicher Überlauf').toBeLessThanOrEqual(0);
  await foto(page, projekt, name);
  return { karte, knopf: lage, knopfHoehe, kontrast, seitenUeberlauf };
}
