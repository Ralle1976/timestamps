import { describe, expect, it } from 'vitest';
import { arcOffsets, captionBottom, gearOffset } from '../quickStampDialLayout';
import type { DockSide, Offset } from '../quickStampDialLayout';

const PUNKT = 46; // diameter of a point on the arc
const ZAHNRAD = 44; // touch size of the customize gear
const STERN = 54; // star button on desktop; the arc starts at its top edge
const LABEL_BREITE = 64; // widest label: "Dienstgang"
const LABEL_UNTEN = 43; // label edges, measured from the centre of its point
const LABEL_OBEN = LABEL_UNTEN - 14;
const HINWEIS = { breite: 244, hoehe: 34 }; // "Ruhezeit bis 05:12 — Stempeln gesperrt"
const SEITEN: readonly DockSide[] = ['end', 'start'];

interface Kreis {
  cx: number;
  cy: number;
  r: number;
}

interface Kasten {
  links: number;
  rechts: number;
  oben: number;
  unten: number;
}

/** A point or the gear, as the round button it is, relative to the star button's top-left. */
function kreis(o: Offset, durchmesser: number, seite: DockSide): Kreis {
  const r = durchmesser / 2;
  return { cx: STERN + o.x + (seite === 'end' ? -r : r), cy: o.y - r, r };
}

/** Label pill of a point: centred below it, hanging 6–20 px under its lower edge. */
function label(von: Kreis, breite: number): Kasten {
  return {
    links: von.cx - breite / 2,
    rechts: von.cx + breite / 2,
    oben: von.cy + LABEL_OBEN,
    unten: von.cy + LABEL_UNTEN,
  };
}

/** The caption above the menu, aligned with the outer edge of the star button. */
function hinweisKasten(seite: DockSide, punkte: Offset[], zahn: Offset): Kasten {
  const rand = seite === 'end' ? STERN : 0;
  const unten = -captionBottom(punkte, zahn);
  return {
    links: seite === 'end' ? rand - HINWEIS.breite : rand,
    rechts: seite === 'end' ? rand : rand + HINWEIS.breite,
    oben: unten - HINWEIS.hoehe,
    unten,
  };
}

const trifft = (a: Kreis, b: Kreis): boolean => Math.hypot(a.cx - b.cx, a.cy - b.cy) < a.r + b.r;

/** Distance from the circle's centre to the nearest point of the box, below the radius. */
function schneidet(l: Kasten, k: Kreis): boolean {
  const nx = Math.max(l.links, Math.min(k.cx, l.rechts));
  const ny = Math.max(l.oben, Math.min(k.cy, l.unten));
  return Math.hypot(nx - k.cx, ny - k.cy) < k.r;
}

const ueberlappt = (a: Kasten, b: Kasten): boolean =>
  a.links < b.rechts && b.links < a.rechts && a.oben < b.unten && b.oben < a.unten;

const abstand = (a: Offset, b: Offset): number => Math.hypot(a.x - b.x, a.y - b.y);

describe('arcOffsets — Punkte im Schnellwahl-Kreis', () => {
  it('haelt bis vier Punkten den Nachbarabstand des vollen Bogens', () => {
    for (const seite of SEITEN) {
      for (let anzahl = 2; anzahl <= 4; anzahl++) {
        const punkte = arcOffsets(anzahl, seite);
        for (let i = 1; i < anzahl; i++) {
          expect(abstand(punkte[i - 1], punkte[i]), `${seite}/${anzahl}`).toBeGreaterThan(87);
          expect(abstand(punkte[i - 1], punkte[i]), `${seite}/${anzahl}`).toBeLessThan(89);
        }
      }
    }
  });

  it('laesst beim Schrumpfen die aeusseren Punkte verschwinden, die uebrigen bleiben stehen', () => {
    for (const seite of SEITEN) {
      const voll = arcOffsets(4, seite);
      for (let anzahl = 1; anzahl < 4; anzahl++) {
        expect(arcOffsets(anzahl, seite), `${seite}/${anzahl}`).toEqual(voll.slice(0, anzahl));
      }
    }
  });

  it('verteilt fuenf und sechs Punkte gleichmaessig auf dem Bogen', () => {
    const fuenf = arcOffsets(5, 'end');
    for (let i = 1; i < 5; i++) {
      expect(abstand(fuenf[i - 1], fuenf[i])).toBeGreaterThan(62);
      expect(abstand(fuenf[i - 1], fuenf[i])).toBeLessThan(70);
    }
    expect(abstand(fuenf[0], fuenf[4])).toBeGreaterThan(180);
    const sechs = arcOffsets(6, 'end');
    for (let i = 1; i < 6; i++) {
      expect(abstand(sechs[i - 1], sechs[i])).toBeGreaterThan(49);
      expect(abstand(sechs[i - 1], sechs[i])).toBeLessThan(56);
    }
  });

  it('setzt einen einzelnen Punkt auf den ersten Platz, links neben dem Zahnrad', () => {
    const [einzeln] = arcOffsets(1, 'end');
    expect(einzeln.x).toBeLessThan(gearOffset('end').x);
    expect(einzeln.y).toBeGreaterThan(-10);
  });

  it('haelt Punkte und Zahnrad in jeder Belegung auseinander', () => {
    for (const seite of SEITEN) {
      for (let anzahl = 1; anzahl <= 6; anzahl++) {
        const runde = [
          ...arcOffsets(anzahl, seite).map((o) => kreis(o, PUNKT, seite)),
          kreis(gearOffset(seite), ZAHNRAD, seite),
        ];
        for (const [i, a] of runde.entries()) {
          for (const b of runde.slice(i + 1)) {
            expect(trifft(a, b), `${seite}/${anzahl}: ${i}`).toBe(false);
          }
        }
      }
    }
  });

  it('laesst jedes Label frei von den anderen Punkten und dem Zahnrad', () => {
    // From five points on, labels would touch their lower neighbour where the arc is
    // steep. The gate never offers more than four (kommen_gehen has five actions and
    // always loses at least one), so that is out of reach today.
    const stern: Kasten = { links: 0, rechts: STERN, oben: 0, unten: STERN };
    for (const seite of SEITEN) {
      for (let anzahl = 1; anzahl <= 4; anzahl++) {
        const punkte = arcOffsets(anzahl, seite).map((o) => kreis(o, PUNKT, seite));
        const zahn = kreis(gearOffset(seite), ZAHNRAD, seite);
        for (const [platz, von] of punkte.entries()) {
          const text = label(von, LABEL_BREITE);
          for (const [i, b] of [zahn, ...punkte].entries()) {
            if (i === platz + 1) continue;
            expect(schneidet(text, b), `${seite}/${anzahl}: Label ${platz + 1}`).toBe(false);
          }
          expect(ueberlappt(text, stern), `${seite}/${anzahl}: Label ${platz + 1}`).toBe(false);
        }
      }
    }
  });

  it('spiegelt das Zahnrad auf die Seite des Bogens', () => {
    expect(gearOffset('end')).toEqual({ x: -70, y: -26 });
    expect(gearOffset('start')).toEqual({ x: 70, y: -26 });
  });
});

describe('captionBottom — Hinweis ueber dem Kreis', () => {
  it('setzt den Hinweis ueber Zahnrad und hoechsten Punkt', () => {
    const zahn = gearOffset('end');
    expect(captionBottom(arcOffsets(1, 'end'), zahn)).toBe(82);
    expect(captionBottom(arcOffsets(2, 'end'), zahn)).toBe(149);
    expect(captionBottom(arcOffsets(4, 'end'), zahn)).toBe(243);
  });

  it('laesst den Hinweis nirgends auf Kreis, Labels oder Stern stossen', () => {
    const stern: Kasten = { links: 0, rechts: STERN, oben: 0, unten: STERN };
    for (const seite of SEITEN) {
      for (let anzahl = 1; anzahl <= 6; anzahl++) {
        const offsets = arcOffsets(anzahl, seite);
        const zahn = gearOffset(seite);
        const hinweis = hinweisKasten(seite, offsets, zahn);
        const runde = [
          ...offsets.map((o) => kreis(o, PUNKT, seite)),
          kreis(zahn, ZAHNRAD, seite),
        ];
        for (const b of runde) {
          expect(schneidet(hinweis, b), `${seite}/${anzahl}`).toBe(false);
        }
        for (const von of runde.slice(0, -1)) {
          expect(ueberlappt(hinweis, label(von, LABEL_BREITE)), `${seite}/${anzahl}`).toBe(false);
        }
        expect(ueberlappt(hinweis, stern), `${seite}/${anzahl}`).toBe(false);
      }
    }
  });
});
