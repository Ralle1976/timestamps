/**
 * Geometry of a text element for visual specs: line count, contrast ratio
 * and whether anything lies over its centre.
 */
import type { Locator, Page } from '@playwright/test';

/** Horizontal extent of the page beyond the viewport (0 = none). */
export function seitenUeberlauf(page: Page): Promise<number> {
  return page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth
  );
}

export interface Textmass {
  zeilen: number;
  /** Contrast ratio of the text against its rendered background. */
  kontrast: number;
  /** Another element than the target (or its child) lies over its centre. */
  verdeckt: string | null;
}

/**
 * Geometry of a text element: line count, contrast ratio from the rendered
 * colours (text against the composited background) and whether anything
 * lies over its centre.
 */
export async function textMessen(ziel: Locator): Promise<Textmass> {
  await ziel.evaluate((el) => el.scrollIntoView({ block: 'center', inline: 'nearest' }));
  return ziel.evaluate((el) => {
    const rgb = (c: string): number[] | null => {
      const m = c.match(/rgba?\(([^)]+)\)/);
      return m ? m[1].split(',').map(Number) : null;
    };
    const luminanz = (c: number[]) => {
      const [r, g, b] = c.slice(0, 3).map((v) => {
        const s = v / 255;
        return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
      });
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    // Layers from the page down to the element, each over the last.
    const ebenen: { farbe: number[]; alpha: number }[] = [];
    for (let k: Element | null = el; k; k = k.parentElement) {
      const c = rgb(getComputedStyle(k).backgroundColor);
      if (c) ebenen.push({ farbe: c, alpha: c[3] ?? 1 });
    }
    const mischen = (oben: number[], alpha: number, unten: number[]) =>
      oben.slice(0, 3).map((v, i) => Math.round(v * alpha + unten[i] * (1 - alpha)));
    let grund = [255, 255, 255];
    for (const ebene of ebenen.reverse()) grund = mischen(ebene.farbe, ebene.alpha, grund);
    const text = rgb(getComputedStyle(el).color) ?? [0, 0, 0];
    const volle = mischen(text, text[3] ?? 1, grund);
    const hell = luminanz(volle);
    const dunkel = luminanz(grund);
    const range = document.createRange();
    range.selectNodeContents(el);
    const zeilen = new Set([...range.getClientRects()].map((r) => Math.round(r.top))).size;
    const r = el.getBoundingClientRect();
    const vorne = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    const verdeckt =
      vorne && vorne !== el && !el.contains(vorne)
        ? `${vorne.tagName.toLowerCase()} class="${vorne.getAttribute('class') ?? ''}"`
        : null;
    return {
      zeilen,
      kontrast: (Math.max(hell, dunkel) + 0.05) / (Math.min(hell, dunkel) + 0.05),
      verdeckt,
    };
  });
}
