/**
 * Rahmen-Guard für `saas_modern` (#99): Die Glas-Flächen-Haarlinie ersetzt nur den
 * Wert neutraler Rahmen-Token (auch mit Alpha-Modifier). Jede ausdrücklich deklarierte
 * Rahmenfarbe muss unverändert durchgehen: semantische Utilities (border-primary-600/30 …),
 * Schichtkanten und Pills. Erwartet ist die Farbe, die das Element außerhalb der
 * Glas-Fläche hätte; dazu trägt eine Probe alle Rahmenfarben-Klassen des Elements
 * (mehrere Deklarationen ergeben dort dieselbe Kaskade) und die Haarlinie der Fläche
 * für neutrale Token. Geprüft werden nur Seiten, für die eine Farbe deklariert ist.
 *
 * Gemessen wird nur der Ruhezustand: Varianten (hover:, focus:, dark:) tragen hier nichts
 * bei. Den Hover-Rahmen prüft saas-modern-rahmen.spec.ts an einer Probe-Kachel.
 */
import type { Page } from '@playwright/test';

/** Selektor der Glas-Flächen-Regel (src/theme/uiVariants.css). */
export const FLAECHEN =
  '[data-ui-variant="saas_modern"] header, .bg-surface:not(input):not(select):not(textarea):not(button):not(td):not(th), [data-ui-variant="saas_modern"] [role="dialog"]:not(.inset-0)';

export interface RahmenFund {
  element: string;
  klassen: string;
  erwartet: string;
  ist: string;
}

export async function rahmenUeberschrieben(page: Page): Promise<RahmenFund[]> {
  return page.evaluate((flaechen) => {
    if (document.documentElement.getAttribute('data-ui-variant') !== 'saas_modern') return [];
    const seiten = { t: 'Top', r: 'Right', b: 'Bottom', l: 'Left' } as const;
    type Seite = keyof typeof seiten;
    const longhand = (el: Element, eigenschaft: string, s: Seite) =>
      (getComputedStyle(el) as unknown as Record<string, string>)[`border${seiten[s]}${eigenschaft}`];
    // Breite, Stil und die neutralen Token (border-ink-border, border-ink-strong) tragen keine eigene Farbe
    const keineFarbe = /^(?:0|2|4|8|t|r|b|l|x|y|e|s|none|solid|dashed|dotted|double|hidden|ink-(?:border|strong)|border)$/;
    /** Seiten, für die das Token eine Farbe deklariert (die App ist LTR: s/e entsprechen l/r); null ohne eigene Farbe */
    const deklarierteSeiten = (token: string): Seite[] | null => {
      if (/^zr-schichtkante-/.test(token)) return ['l'];
      if (/^zr-pill-/.test(token)) return ['t', 'r', 'b', 'l'];
      const m = /^border-(?:([trblxyse])-)?(.+)$/.exec(token);
      if (!m) return null;
      const farbe = m[2].replace(/\/[\d.]+$/, '');
      if (keineFarbe.test(farbe) || /^\[(?:length:[^\]]*|[^\]]*(?:px|rem|em|%))\]$/.test(farbe)) return null;
      if (!m[1]) return ['t', 'r', 'b', 'l'];
      return ({ s: ['l'], e: ['r'], x: ['l', 'r'], y: ['t', 'b'] } as Record<string, Seite[]>)[m[1]] ?? [m[1] as Seite];
    };
    // Haarlinie einer neutralen Glas-Fläche: Auf der Probe gelten neutrale Token damit wie auf der Fläche
    const neutral = document.createElement('div');
    neutral.className = 'bg-surface border';
    document.body.appendChild(neutral);
    const haarlinie = getComputedStyle(neutral).getPropertyValue('--zr-frame').trim();
    neutral.remove();

    const funde: RahmenFund[] = [];
    for (const el of document.querySelectorAll(flaechen)) {
      const r = el.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) continue;
      const farben: string[] = [];
      const seitenMitFarbe = new Set<Seite>();
      for (const token of (el.getAttribute('class') || '').split(/\s+/)) {
        const s = deklarierteSeiten(token);
        if (s) {
          farben.push(token);
          for (const seite of s) seitenMitFarbe.add(seite);
        }
      }
      const sichtbar = [...seitenMitFarbe].filter((s) => parseFloat(longhand(el, 'Width', s)) > 0);
      if (sichtbar.length === 0) continue;
      const probe = document.createElement('div');
      probe.className = `border ${farben.join(' ')}`;
      probe.style.color = getComputedStyle(el).color;
      if (haarlinie) probe.style.setProperty('--zr-frame', haarlinie);
      document.body.appendChild(probe);
      const abweichend = sichtbar.find((s) => longhand(probe, 'Color', s) !== longhand(el, 'Color', s));
      const erwartet = abweichend ? longhand(probe, 'Color', abweichend) : '';
      probe.remove();
      if (abweichend) {
        funde.push({
          element: `${el.tagName.toLowerCase()}."${(el.textContent || '').trim().slice(0, 30)}"`,
          klassen: farben.join(' '),
          erwartet,
          ist: longhand(el, 'Color', abweichend),
        });
      }
    }
    return funde;
  }, FLAECHEN);
}
