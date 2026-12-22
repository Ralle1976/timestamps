/**
 * Nachweis-Helfer für die Specs zu #223: Fotos und Messbericht unter
 * visual-proof/qa-223-urlaubskonto-speichern. OmniParser ist auf diesem Runner
 * nicht vorhanden; die Fotos werden per read_file geprüft, die Messwerte
 * (Kontrast, Verdeckung, Seitenüberlauf) landen im Bericht.
 */
import type { Locator, Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';

export const AUSGABE = path.join(process.cwd(), 'visual-proof', 'qa-223-urlaubskonto-speichern');

/** Foto eines Elements (Abschnitt, Karte, Meldung), Übergänge auf den Endzustand gespult. */
export async function foto(ziel: Locator, projekt: string, name: string): Promise<void> {
  fs.mkdirSync(AUSGABE, { recursive: true });
  await ziel.scrollIntoViewIfNeeded();
  await ziel.screenshot({ path: path.join(AUSGABE, `${projekt}-${name}.png`), animations: 'disabled' });
}

/** Foto des sichtbaren Ausschnitts oben auf der Seite: Jahresfeld und eigene Karte bzw. ihr Hinweis. */
export async function fotoSeite(page: Page, projekt: string, name: string): Promise<void> {
  fs.mkdirSync(AUSGABE, { recursive: true });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.mouse.move(0, 0);
  await page.screenshot({ path: path.join(AUSGABE, `${projekt}-${name}.png`), animations: 'disabled' });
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
