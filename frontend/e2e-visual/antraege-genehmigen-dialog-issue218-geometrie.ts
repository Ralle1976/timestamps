/**
 * Messhelfer zu #218: Lage des Rückfrage-Dialogs, gemessen im DOM.
 * OmniParser ist auf diesem Runner nicht vorhanden; die Fotos werden per read_file
 * gesichtet, die Messwerte (Overlay, Dialogfläche, Titel, Treffer an Ecken und
 * Titelmitte, Fokus, Knopfhöhen) landen im Bericht unter
 * visual-proof/qa-218-antraege-genehmigen-dialog.
 */
import type { Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';

export const AUSGABE = path.join(process.cwd(), 'visual-proof', 'qa-218-antraege-genehmigen-dialog');

interface Rechteck {
  x: number;
  y: number;
  breite: number;
  hoehe: number;
  rechts: number;
  unten: number;
}

export interface DialogMesswerte {
  fenster: { breite: number; hoehe: number; scrollY: number; maxScroll: number };
  uiVariant: string;
  /** Computed backdrop-filter of the surface the trigger sits in: the cause of #218. */
  karteBackdropFilter: string;
  /** From the overlay up to <html>: where the dialog hangs. */
  kette: string[];
  overlay: Rechteck | null;
  flaeche: Rechteck | null;
  titel: Rechteck | null;
  flaecheStil: { hintergrund: string; backdropFilter: string } | null;
  eckenGetroffen: boolean[];
  titelGetroffen: boolean;
  fokusInDialog: boolean;
  fokus: string;
  bodyOverflow: string;
  knoepfe: Array<{ text: string; hoehe: number; breite: number; lahm: boolean }>;
}

/**
 * Measures the open dialog as it stands, without scrolling or moving anything, and
 * names every rule it breaks. The measurement is taken before the page is touched
 * again, so a dialog that hangs on the card shows the same numbers as the ticket.
 */
export async function dialogMessen(page: Page): Promise<{ messwerte: DialogMesswerte; befunde: string[] }> {
  const m = await page.evaluate(() => {
    const rechteck = (el: Element | null) => {
      if (!el) return null;
      const b = el.getBoundingClientRect();
      return {
        x: Math.round(b.left),
        y: Math.round(b.top),
        breite: Math.round(b.width),
        hoehe: Math.round(b.height),
        rechts: Math.round(b.right),
        unten: Math.round(b.bottom),
      };
    };
    const overlay = document.querySelector<HTMLElement>('[role="dialog"][aria-modal="true"]');
    const flaeche = overlay?.firstElementChild ?? null;
    const titel = document.getElementById('confirm-dialog-title');
    const kette: string[] = [];
    for (let el: Element | null = overlay; el; el = el.parentElement) {
      kette.push(el.tagName.toLowerCase() + (el.id ? `#${el.id}` : ''));
    }
    const trifftOverlay = (x: number, y: number) => {
      const el = document.elementFromPoint(x, y);
      return Boolean(el && overlay?.contains(el));
    };
    const karte = document
      .querySelector('[data-testid="approval-open-confirm-btn"]')
      ?.closest('.bg-surface');
    const akt = document.activeElement;
    const stil = flaeche ? getComputedStyle(flaeche) : null;
    const titelBox = titel?.getBoundingClientRect();
    return {
      fenster: {
        breite: window.innerWidth,
        hoehe: window.innerHeight,
        scrollY: Math.round(window.scrollY),
        maxScroll: document.documentElement.scrollHeight - window.innerHeight,
      },
      uiVariant: document.documentElement.dataset.uiVariant ?? '',
      karteBackdropFilter: karte ? getComputedStyle(karte).backdropFilter : '',
      kette,
      overlay: rechteck(overlay),
      flaeche: rechteck(flaeche),
      titel: rechteck(titel),
      flaecheStil: stil ? { hintergrund: stil.backgroundColor, backdropFilter: stil.backdropFilter } : null,
      eckenGetroffen: [
        [2, 2],
        [window.innerWidth - 3, 2],
        [2, window.innerHeight - 3],
        [window.innerWidth - 3, window.innerHeight - 3],
      ].map(([x, y]) => trifftOverlay(x, y)),
      titelGetroffen: titelBox
        ? trifftOverlay(titelBox.left + titelBox.width / 2, titelBox.top + titelBox.height / 2)
        : false,
      fokusInDialog: Boolean(akt && overlay?.contains(akt)),
      fokus: akt
        ? `${akt.tagName.toLowerCase()}${akt.id ? `#${akt.id}` : ''}${
            akt.getAttribute('data-testid') ? `[${akt.getAttribute('data-testid')}]` : ''
          }: „${(akt.textContent ?? '').trim().slice(0, 40)}“`
        : 'null',
      bodyOverflow: document.body.style.overflow,
      knoepfe: overlay
        ? Array.from(overlay.querySelectorAll('button')).map((b) => {
            const r = b.getBoundingClientRect();
            return {
              text: (b.textContent ?? '').trim(),
              hoehe: Math.round(r.height),
              breite: Math.round(r.width),
              lahm: b.disabled,
            };
          })
        : [],
    };
  });

  const { fenster, overlay, flaeche, titel } = m;
  const befunde: string[] = [];
  const nahe = (a: number, b: number) => Math.abs(a - b) <= 1;
  if (!overlay) {
    return { messwerte: m, befunde: ['kein Dialog mit role="dialog" und aria-modal="true" geöffnet'] };
  }
  if (
    !nahe(overlay.x, 0) ||
    !nahe(overlay.y, 0) ||
    !nahe(overlay.breite, fenster.breite) ||
    !nahe(overlay.hoehe, fenster.hoehe)
  ) {
    befunde.push(
      `Overlay deckt nicht das Fenster (Overlay x ${overlay.x} bis ${overlay.rechts}, y ${overlay.y} bis ${overlay.unten}; ` +
        `Fenster ${fenster.breite} × ${fenster.hoehe})`,
    );
  }
  if (m.kette.length !== 3 || m.kette[1] !== 'body') {
    befunde.push(`Overlay hängt nicht direkt unter dem Body, sondern in: ${m.kette.slice(1).join(' > ')}`);
  }
  if (flaeche) {
    if (flaeche.y < 0 || flaeche.unten > fenster.hoehe || flaeche.x < 0 || flaeche.rechts > fenster.breite) {
      befunde.push(
        `Dialogfläche ragt aus dem Fenster (y ${flaeche.y} bis ${flaeche.unten}, x ${flaeche.x} bis ${flaeche.rechts})`,
      );
    }
    if (m.flaecheStil?.backdropFilter === 'none') {
      befunde.push('Dialogfläche hat die Glas-Regel des Standarddesigns verloren (kein backdrop-filter)');
    }
  } else {
    befunde.push('Dialog hat keine Fläche');
  }
  if (titel) {
    if (titel.y < 0 || titel.unten > fenster.hoehe) {
      befunde.push(`Titel liegt außerhalb des sichtbaren Bereichs (y ${titel.y} bis ${titel.unten})`);
    }
    if (!m.titelGetroffen) befunde.push('Titel ist an seiner Mitte verdeckt');
  } else {
    befunde.push('Dialog hat keinen Titel (#confirm-dialog-title)');
  }
  m.eckenGetroffen.forEach((getroffen, i) => {
    if (!getroffen) {
      const ecken = ['links oben', 'rechts oben', 'links unten', 'rechts unten'];
      befunde.push(`Overlay deckt die Ecke ${ecken[i]} nicht`);
    }
  });
  if (!m.fokusInDialog) befunde.push(`Fokus liegt nicht im Dialog, sondern auf: ${m.fokus}`);
  m.knoepfe
    .filter((k) => k.hoehe < 44 || k.breite < 44)
    .forEach((k) => befunde.push(`Knopf „${k.text}“ ist ${k.breite} × ${k.hoehe} px (unter 44 px)`));
  return { messwerte: m, befunde };
}

/** Which element holds the focus, as a short readable label. */
export async function fokusLabel(page: Page): Promise<string> {
  return page.evaluate(() => {
    const akt = document.activeElement;
    if (!akt) return 'null';
    return `${akt.tagName.toLowerCase()}${akt.id ? `#${akt.id}` : ''}${
      akt.getAttribute('data-testid') ? `[${akt.getAttribute('data-testid')}]` : ''
    }: „${(akt.textContent ?? '').trim().slice(0, 40)}“`;
  });
}

/** Foto des sichtbaren Ausschnitts, wie der Genehmiger ihn gerade sieht. */
export async function foto(page: Page, projekt: string, name: string): Promise<void> {
  fs.mkdirSync(AUSGABE, { recursive: true });
  await page.mouse.move(0, 0);
  await page.screenshot({ path: path.join(AUSGABE, `${projekt}-${name}.png`), animations: 'disabled' });
}

/** Messwerte je Schritt für den QA-Bericht (ein JSON je Projekt). */
export function bericht(projekt: string, name: string, inhalt: unknown): void {
  fs.mkdirSync(AUSGABE, { recursive: true });
  const datei = path.join(AUSGABE, `bericht-${projekt}.json`);
  const alt: Record<string, unknown> = fs.existsSync(datei)
    ? JSON.parse(fs.readFileSync(datei, 'utf8'))
    : {};
  fs.writeFileSync(datei, JSON.stringify({ ...alt, [name]: inhalt }, null, 2));
}
