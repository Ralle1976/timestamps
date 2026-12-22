/**
 * Layout gate of the Urlaubskonto admin section (#123): every input, select
 * and button must be bringable fully into view, stand at least 40 px high and
 * keep its centre free of other elements.
 *
 * Each control is measured after it was scrolled into the middle of the
 * viewport. On the phone the fixed navigation covers the lower 64 px of the
 * screen, so where the page happens to stand says nothing about whether a
 * control can be reached — the centred position does. Nothing rendered is
 * skipped: a control that cannot be centred, or that is in view only because
 * scrolling moved a container no user can scroll, is reported as clipped; one
 * that has collapsed to nothing as too small.
 *
 * Not caught: a control whose centre is free but whose edge is covered, and
 * controls that are transparent.
 */
import { expect, type Page } from '@playwright/test';

export const URLAUBSKONTEN_BEREICH = '[data-testid="urlaubskonten-admin-section"]';
const MIN_HOEHE = 40;

/**
 * Fails naming every control that is clipped, too small or covered; returns the
 * number judged. `bereich` is the root to measure in (default: the admin section).
 */
export async function pruefeUrlaubskontenLayout(
  page: Page,
  bereich: string = URLAUBSKONTEN_BEREICH
): Promise<number> {
  const befund = await page.evaluate(
    ({ section, minHoehe }) => {
      const name = (el: Element): string => {
        const kennung = el.getAttribute('data-testid') ?? el.getAttribute('aria-label');
        const text =
          (el as HTMLInputElement).labels?.[0]?.textContent ?? el.textContent ?? '';
        return `${el.tagName}:${kennung ?? (text.trim().slice(0, 40) || el.getAttribute('type'))}`;
      };
      const rahmen = (r: DOMRect): string =>
        `${Math.round(r.left)}..${Math.round(r.right)} x ${Math.round(r.top)}..${Math.round(r.bottom)}`;

      /**
       * The part of the control that lies in the viewport and in every
       * ancestor that clips or scrolls. Scripted scrolling also moves
       * containers with overflow hidden that no user can reach into, so their
       * window counts at scroll position zero.
       */
      const sichtbar = (el: Element, r: DOMRect): DOMRect => {
        let l = Math.max(r.left, 0);
        let t = Math.max(r.top, 0);
        let re = Math.min(r.right, document.documentElement.clientWidth);
        let b = Math.min(r.bottom, window.innerHeight);
        for (let a = el.parentElement; a; a = a.parentElement) {
          const s = getComputedStyle(a);
          if (s.overflowX === 'visible' && s.overflowY === 'visible') continue;
          const box = a.getBoundingClientRect();
          if (s.overflowX !== 'visible') {
            const dx = s.overflowX === 'auto' || s.overflowX === 'scroll' ? 0 : a.scrollLeft;
            l = Math.max(l, box.left + parseFloat(s.borderLeftWidth) - dx);
            re = Math.min(re, box.right - parseFloat(s.borderRightWidth) - dx);
          }
          if (s.overflowY !== 'visible') {
            const dy = s.overflowY === 'auto' || s.overflowY === 'scroll' ? 0 : a.scrollTop;
            t = Math.max(t, box.top + parseFloat(s.borderTopWidth) - dy);
            b = Math.min(b, box.bottom - parseFloat(s.borderBottomWidth) - dy);
          }
        }
        return new DOMRect(Math.min(l, re), Math.min(t, b), Math.max(0, re - l), Math.max(0, b - t));
      };

      const clipped: string[] = [];
      const smallTargets: string[] = [];
      const overlaps: string[] = [];
      let geprueft = 0;
      const root = document.querySelector(section);
      if (root) {
        for (const el of Array.from(root.querySelectorAll('input, select, button'))) {
          // Not rendered at all (display none, hidden input): no layout object.
          if (!el.checkVisibility({ visibilityProperty: true })) continue;
          el.scrollIntoView({ behavior: 'instant', block: 'center', inline: 'center' });
          const r = el.getBoundingClientRect();
          geprueft++;
          if (r.height < minHoehe) smallTargets.push(`${name(el)}:${Math.round(r.height)}`);
          const s = sichtbar(el, r);
          if (s.width < r.width - 1 || s.height < r.height - 1) {
            clipped.push(`${name(el)}: sichtbar ${rahmen(s)}, ganz ${rahmen(r)}`);
          }
          const cx = Math.min(
            Math.max(r.left + r.width / 2, 1),
            document.documentElement.clientWidth - 2
          );
          const cy = Math.min(Math.max(r.top + r.height / 2, 1), window.innerHeight - 2);
          const hit = document.elementFromPoint(cx, cy);
          if (hit && hit !== el && !el.contains(hit)) overlaps.push(`${name(el)}->${name(hit)}`);
        }
      } else {
        clipped.push('missing section');
      }
      return {
        docOverflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
        clipped,
        smallTargets,
        overlaps,
        geprueft,
      };
    },
    { section: bereich, minHoehe: MIN_HOEHE }
  );

  expect(befund.docOverflow, 'die Seite ist seitlich scrollbar').toBe(false);
  expect(befund.clipped, 'abgeschnitten').toEqual([]);
  expect(befund.smallTargets, 'kleiner als 40 px hoch').toEqual([]);
  expect(befund.overlaps, 'verdeckt').toEqual([]);
  return befund.geprueft;
}
