/**
 * Messhelfer zu #219 (issue219-symbol-abstand.spec.ts): Luft zwischen Symbol und
 * Beschriftung im DOM messen und verlangen, den Ausschnitt vergrößert aufnehmen.
 */
import { expect, type Locator, type Page } from '@playwright/test';
import path from 'node:path';
import { mkdirSync, writeFileSync } from 'node:fs';

export const OUT_DIR = path.join(process.cwd(), 'visual-proof', 'issue219');
/** Die übliche Luft im Projekt: 4 px beim 14-px-Symbol, 6 bis 8 px beim 16-px-Symbol. */
export const MINDEST = 4;
export const HÖCHSTENS = 8;

/** Luft in px zwischen dem Symbol eines Elements und dem nächsten Schriftzeichen. */
export function symbolLuft(element: Locator): Promise<number> {
  return element.evaluate((el) => {
    // Symbol ist das Icon oder, ohne Icon, ein Schmuck-Zeichen wie das „Σ“ vor einer Spalte.
    const symbol =
      el.querySelector('svg')?.getBoundingClientRect() ??
      el.querySelector('[aria-hidden="true"]')?.getBoundingClientRect();
    if (!symbol) throw new Error('Element ohne Symbol');
    const range = document.createRange();
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let links = Infinity;
    let rechts = -Infinity;
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      // Der Text eines Schmuck-Zeichens gehört zum Symbol, nicht zur Beschriftung.
      if (n.parentElement?.closest('[aria-hidden="true"]')) continue;
      for (const m of (n.textContent ?? '').matchAll(/\S+/g)) {
        range.setStart(n, m.index!);
        range.setEnd(n, m.index! + m[0].length);
        const r = range.getClientRects()[0];
        if (!r) continue;
        links = Math.min(links, r.left);
        rechts = Math.max(rechts, r.right);
      }
    }
    // Symbol vor der Beschriftung: bis zum ersten Zeichen messen, sonst vom letzten zurück.
    return symbol.left < links ? links - symbol.right : symbol.left - rechts;
  });
}

/** Misst die Luft eines Elements, hält sie fest und verlangt MINDEST bis HÖCHSTENS. */
export async function pruefe(element: Locator, name: string, messung: Record<string, number>) {
  const wert = Math.round((await symbolLuft(element)) * 2) / 2;
  messung[name] = wert;
  expect
    .soft(wert, `${name}: Luft zwischen Symbol und Beschriftung`)
    .toBeGreaterThanOrEqual(MINDEST);
  expect
    .soft(wert, `${name}: Luft zwischen Symbol und Beschriftung`)
    .toBeLessThanOrEqual(HÖCHSTENS);
  return wert;
}

/** Ausschnitt um ein Element, etwa dreifach vergrößert: so ist die Luft im Beweisbild abzulesen. */
export async function zoomAufnahme(page: Page, element: Locator, datei: string) {
  // Mittig statt "if needed": ein nur angeschnittenes Element gilt schon als sichtbar.
  await element.evaluate((el) => el.scrollIntoView({ block: 'center', inline: 'center' }));
  const r = await element.boundingBox();
  if (!r) throw new Error(`kein Ausschnitt für ${datei}`);
  const { scrollX, scrollY, dpr, hoehe } = await page.evaluate(() => ({
    scrollX: window.scrollX,
    scrollY: window.scrollY,
    dpr: window.devicePixelRatio,
    hoehe: window.innerHeight,
  }));
  if (r.y < 14 || r.y + r.height + 14 > hoehe) {
    throw new Error(`${datei}: Ausschnitt ragt aus dem sichtbaren Bereich`);
  }
  const clip = { x: r.x - 24, y: r.y - 14, width: r.width + 48, height: r.height + 28 };
  // Smartphones zeichnen ohnehin mit 2,6-fachem Pixelfaktor. Ihr CDP-Ausschnitt mit
  // clip.scale verstellt den Faktor, deshalb bekommt nur der Desktop (Faktor 1) kurz Faktor 3.
  if (dpr !== 1) {
    await page.screenshot({ path: datei, clip });
    return;
  }
  const { width, height } = page.viewportSize()!;
  const sitzung = await page.context().newCDPSession(page);
  const setzeFaktor = (deviceScaleFactor: number) =>
    sitzung.send('Emulation.setDeviceMetricsOverride', {
      width,
      height,
      deviceScaleFactor,
      mobile: false,
    });
  await setzeFaktor(3);
  try {
    const { data } = await sitzung.send('Page.captureScreenshot', {
      format: 'png',
      clip: { ...clip, x: clip.x + scrollX, y: clip.y + scrollY, scale: 1 },
    });
    writeFileSync(datei, Buffer.from(data, 'base64'));
  } finally {
    // Der Faktor 3 gilt nur für diese Aufnahme, auch wenn sie scheitert.
    await setzeFaktor(1);
    await sitzung.detach();
  }
}

/** Ordner für die Beweisbilder anlegen und den Namenszusatz des Geräts liefern. */
export function geraet(projekt: string): 'desktop' | 'mobil' {
  mkdirSync(OUT_DIR, { recursive: true });
  return projekt === 'mobil' ? 'mobil' : 'desktop';
}
