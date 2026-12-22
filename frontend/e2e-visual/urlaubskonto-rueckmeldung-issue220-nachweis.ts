/**
 * Nachweis-Helfer für den Ablauf zu #220: Fotos des sichtbaren Ausschnitts und
 * Messbericht unter visual-proof/qa-220-urlaubskonto-rueckmeldung. OmniParser
 * ist auf diesem Runner nicht vorhanden; die Fotos werden per read_file geprüft,
 * die Messwerte (Lage im Viewport, Fokus) landen im Bericht.
 */
import type { Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';

export const AUSGABE = path.join(process.cwd(), 'visual-proof', 'qa-220-urlaubskonto-rueckmeldung');

/** Foto dessen, was nach einem Schritt im Fenster steht – ohne selbst zu scrollen. */
export async function fotoAusschnitt(page: Page, projekt: string, name: string): Promise<void> {
  fs.mkdirSync(AUSGABE, { recursive: true });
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
