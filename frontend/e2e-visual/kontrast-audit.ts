/**
 * WCAG-Kontrast im echten Render: jeder sichtbare Text gegen seinen
 * Hintergrund, translucente Ebenen (z. B. bg-ink-border/40) eingerechnet.
 * Symbole (SVG) brauchen 3:1, Text 4,5:1 bzw. 3:1 ab großer Schrift.
 * Geliefert wird die Liste der Verstoesse — leer bedeutet bestanden.
 *
 * Die Messung laeuft im Browser: page.evaluate erwartet eine Funktion ohne
 * TypeScript-Annotationen, der Code dort ist bewusst reines JavaScript.
 */
import type { Page } from '@playwright/test';

export async function kontrastVerstoesse(page: Page, bereich: string): Promise<string[]> {
  return page.evaluate(async (selector) => {
    const laufende = document.getAnimations().filter((a) => {
      if (a.playState !== 'running') return false;
      const timing = a.effect?.getComputedTiming();
      return !timing || (Number.isFinite(timing.iterations) && Number.isFinite(Number(timing.endTime ?? 0)));
    });
    if (laufende.length > 0) {
      await Promise.race([
        Promise.allSettled(laufende.map((a) => a.finished)),
        new Promise((resolve) => setTimeout(resolve, 350)),
      ]);
    }

    const farbe = (s) => {
      const m = s.match(/^rgba?\(([^)]+)\)$/);
      if (!m) return null;
      const [r, g, b, a = 1] = m[1].split(/[\s,/]+/).filter(Boolean).map(Number);
      return [r, g, b, a];
    };
    // Farbe mit Alpha ueber einer anderen Farbe.
    const ueber = (oben, unten) => unten.slice(0, 3).map((c, i) => oben[i] * oben[3] + c * (1 - oben[3]));
    const lum = (c) => {
      const [r, g, b] = c.slice(0, 3).map((v) => {
        const s = v / 255;
        return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
      });
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    const ratio = (a, b) => {
      const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p);
      return (x + 0.05) / (y + 0.05);
    };
    const kette = (el) => {
      const out = [];
      for (let n = el; n; n = n.parentElement) out.unshift(n);
      return out;
    };
    const hintergrund = (el) => {
      let bg = [255, 255, 255];
      for (const n of kette(el)) {
        const c = farbe(getComputedStyle(n).backgroundColor);
        if (c && c[3] > 0) bg = ueber(c, bg);
      }
      return bg;
    };
    const deckkraft = (el) => kette(el).reduce((o, n) => o * Number(getComputedStyle(n).opacity), 1);
    // Wo stand der Text? Naechster Testfall-Name plus Klassen — zum Finden im Quelltext.
    const fund = (el) => {
      const testid = el.closest('[data-testid]')?.getAttribute('data-testid') ?? '';
      const klassen = (el.getAttribute('class') ?? '').split(/\s+/).filter(Boolean).slice(0, 3).join('.');
      return `${el.tagName.toLowerCase()}${testid ? `[${testid.slice(0, 40)}]` : ''}${klassen ? `.${klassen}` : ''}`;
    };

    const wurzel = document.querySelector(selector);
    if (!wurzel) return [`${selector} nicht gefunden`];
    const out = [];
    for (const el of wurzel.querySelectorAll('*')) {
      const style = getComputedStyle(el);
      const rect = el.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0 || style.visibility === 'hidden') continue;
      if (
        el.classList.contains('sr-only') ||
        (rect.width <= 1 && rect.height <= 1 && style.overflow === 'hidden')
      ) {
        continue;
      }
      // Ausgegraute Schaltflaechen sind keine aktive Bedienung — WCAG stellt keine Anspueche.
      if (el.closest(':disabled')) continue;
      const vorn = farbe(style.color);
      if (!vorn) continue;
      const bg = hintergrund(el);
      const sichtbar = ueber([...vorn.slice(0, 3), vorn[3] * deckkraft(el)], bg);
      if (el.tagName.toLowerCase() === 'svg') {
        const r = ratio(sichtbar, bg);
        if (r < 3) {
          out.push(`Symbol ${r.toFixed(2)}:1 (braucht 3) — ${el.getAttribute('aria-label') ?? el.parentElement?.textContent?.slice(0, 40)}`);
        }
        continue;
      }
      const text = [...el.childNodes]
        .filter((n) => n.nodeType === Node.TEXT_NODE)
        .map((n) => n.textContent ?? '')
        .join(' ')
        .trim();
      if (!text) continue;
      const px = parseFloat(style.fontSize);
      const gross = px >= 24 || (px >= 18.66 && Number(style.fontWeight) >= 700);
      const r = ratio(sichtbar, bg);
      if (r < (gross ? 3 : 4.5)) {
        out.push(`Text ${r.toFixed(2)}:1 (braucht ${gross ? 3 : 4.5}) — „${text.slice(0, 50)}" · ${fund(el)}`);
      }
    }
    return out;
  }, bereich);
}
