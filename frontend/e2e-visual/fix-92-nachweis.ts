/**
 * Nachweis-Helfer für fix-92-stempelfolge-fenster.spec.ts: Fotos, Messbericht
 * und die Geometrie der Stempelkarte.
 *
 * Die Geometrie misst Playwright an den Boxen der Karte (Hinweis, Status-Chip,
 * Knöpfe, Notizfeld): keine Überlappung, alles in der Karte, keine seitliche
 * Bildlaufleiste, Knöpfe ab 44 px. OmniParser ist auf diesem Runner nicht
 * vorhanden; die Messwerte landen im Bericht, die Fotos in visual-proof/.
 */
import { expect, type Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';

export const AUSGABE = path.join(process.cwd(), 'visual-proof', 'qa-92-stempelfolge-fenster');

export async function foto(page: Page, projekt: string, name: string): Promise<void> {
  fs.mkdirSync(AUSGABE, { recursive: true });
  // Der Zeiger steht nach einem Klick noch auf dem Knopf, der jetzt an dieser Stelle
  // liegt - das Foto soll den ruhenden Zustand zeigen.
  await page.mouse.move(0, 0);
  // Endliche Übergänge (Hover-Farbe, Einblenden) auf den Endzustand gespult: sonst
  // friert das Foto einen halben Farbwechsel ein.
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

interface Box {
  name: string;
  x: number;
  y: number;
  breite: number;
  hoehe: number;
}

export interface Geometrie {
  boxen: Box[];
  ueberlappungen: string[];
  ausserhalb: string[];
  horizontaleUeberbreite: number;
  kleinsterKnopf: number;
}

async function geographie(page: Page): Promise<Geometrie> {
  return page.evaluate(() => {
    const karte = document.querySelector('[data-tour="stamp-panel"]');
    if (!karte) throw new Error('Stempelkarte nicht gefunden');
    const elemente: [string, Element | null][] = [
      ['hinweis', document.querySelector('[data-testid="offener-vortag-warning"]')],
      ['status', document.querySelector('[data-testid="stamp-status-badge"]')],
      ['notiz', document.querySelector('#clockin-notiz')],
    ];
    document
      .querySelectorAll('[data-testid^="stamp-btn-"]')
      .forEach((k) => elemente.push([k.getAttribute('data-testid') ?? 'knopf', k]));

    const sichtbar = (el: Element | null): DOMRect | null => {
      if (!el) return null;
      const r = el.getBoundingClientRect();
      return r.width > 0 && r.height > 0 ? r : null;
    };
    const rahmen = sichtbar(karte);
    if (!rahmen) throw new Error('Stempelkarte hat keine Fläche');
    const boxen: Box[] = [];
    const ausserhalb: string[] = [];
    for (const [name, el] of elemente) {
      const r = sichtbar(el);
      if (!r) continue;
      boxen.push({
        name,
        x: Math.round(r.left),
        y: Math.round(r.top),
        breite: Math.round(r.right - r.left),
        hoehe: Math.round(r.bottom - r.top),
      });
      if (
        r.left < rahmen.left - 0.5 ||
        r.right > rahmen.right + 0.5 ||
        r.top < rahmen.top - 0.5 ||
        r.bottom > rahmen.bottom + 0.5
      ) {
        ausserhalb.push(name);
      }
    }

    const ueberlappungen: string[] = [];
    for (let i = 0; i < boxen.length; i++) {
      for (let j = i + 1; j < boxen.length; j++) {
        const a = boxen[i];
        const b = boxen[j];
        const breite = Math.min(a.x + a.breite, b.x + b.breite) - Math.max(a.x, b.x);
        const hoehe = Math.min(a.y + a.hoehe, b.y + b.hoehe) - Math.max(a.y, b.y);
        if (breite > 1 && hoehe > 1) {
          ueberlappungen.push(`${a.name} ∩ ${b.name} = ${Math.round(breite * hoehe)} px²`);
        }
      }
    }

    const knoepfe = boxen.filter((b) => b.name.startsWith('stamp-btn-')).map((b) => b.hoehe);
    return {
      boxen,
      ueberlappungen,
      ausserhalb,
      horizontaleUeberbreite:
        Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth,
      kleinsterKnopf: knoepfe.length ? Math.min(...knoepfe) : 0,
    };
  });
}

/**
 * Wartet, bis kein Toast mehr da ist: die Fotos zeigen den ruhenden Zustand. Der
 * Toast eines früheren Schritts kann später erscheinen als der des letzten.
 */
export async function toastWeg(page: Page): Promise<void> {
  await expect(page.locator('[data-rht-toaster] [role="status"]')).toHaveCount(0, {
    timeout: 10_000,
  });
}

/**
 * Scrollt ein Element ganz ins Bild - auf dem Smartphone bis oberhalb der
 * Fixierten Navigation, sonst bis zum Fensterrand. Steht es schon ganz da, bleibt
 * die Seite, wo sie ist (dann ist die Kopfzeile mit im Foto). Ist es höher als
 * der Platz, beginnt es oben: Hinweis, Status und Knöpfe sind dann zu sehen.
 */
export async function insBild(page: Page, selector: string): Promise<void> {
  await page.locator(selector).evaluate((el) => {
    const nav = document.querySelector('[data-testid="mobile-bottom-nav"]');
    const sichtbarBis =
      nav && getComputedStyle(nav).display !== 'none'
        ? nav.getBoundingClientRect().top
        : window.innerHeight;
    const r = el.getBoundingClientRect();
    if (r.top >= 0 && r.bottom <= sichtbarBis) return;
    const zielTop = r.height > sichtbarBis ? 0 : Math.max(0, (sichtbarBis - r.height) / 2);
    el.scrollIntoView({ block: 'start', behavior: 'instant' });
    window.scrollBy(0, -zielTop);
  });
}

/** Misst die Karte, besteht alle Regeln, schreibt den Bericht und macht das Foto. */
export async function kartePruefen(page: Page, projekt: string, schritt: string): Promise<void> {
  // Mobil ist die Karte höher als der Bildschirm: das erste Foto zeigt den Seitenanfang
  // mit der Kopfleiste, das zweite die ganze Karte oberhalb der Tab-Leiste.
  if (projekt === 'mobil') {
    await page.evaluate(() => window.scrollTo(0, 0));
    await foto(page, projekt, `${schritt}-seite`);
  }
  await insBild(page, '[data-tour="stamp-panel"]');
  const geo = await geographie(page);
  expect(geo.ueberlappungen, `${schritt}: Elemente der Karte überlappen sich`).toEqual([]);
  expect(geo.ausserhalb, `${schritt}: Elemente ragen aus der Karte`).toEqual([]);
  expect(geo.horizontaleUeberbreite, `${schritt}: Seite scrollt seitlich`).toBeLessThanOrEqual(0);
  expect(geo.kleinsterKnopf, `${schritt}: Knopf unter 44 px`).toBeGreaterThanOrEqual(44);
  bericht(projekt, `geometrie-${schritt}`, geo);
  await foto(page, projekt, schritt);
}
