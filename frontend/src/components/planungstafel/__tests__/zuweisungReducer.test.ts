import { describe, expect, it } from 'vitest';
import {
  ALLE_WOCHENTAGE, LEER, MONTAG_BIS_FREITAG, gewaehlteSpuren, reducer, verlaufReducer, zelleGewaehlt,
} from '../workbench/zuweisung';
import { WOCHENTAGE } from './planerHelfer';

const MO_DI = WOCHENTAGE.slice(0, 2);
const DO_FR = WOCHENTAGE.slice(3);
const montag = { von: '2026-12-14', bis: '2026-12-18', wochentage: MONTAG_BIS_FREITAG };
const doFr = { von: '2026-12-17', bis: '2026-12-18', wochentage: ALLE_WOCHENTAGE };

function zellen(spurId: string, tage: string[]): string[] {
  return tage.map((d) => `${spurId}|${d}`);
}

describe('reducer', () => {
  const haken = (spurId: string) => ({ typ: 'spurToggle' as const, spurId, bereich: montag });

  it('fuehrt durch die Bedienung: Auftrag waehlen, Spur haken, Bereich, Abbrechen', () => {
    let s = reducer({ modus: 'leer' }, { typ: 'auftragWaehlen', auftragId: 'a1', bereich: montag });
    expect(s).toMatchObject({ modus: 'zuweisen', auftragId: 'a1', zellen: [] });
    s = reducer(s, haken('m-anna'));
    expect(s).toMatchObject({ zellen: zellen('m-anna', WOCHENTAGE) });
    s = reducer(s, haken('r-sprinter'));
    s = reducer(s, haken('r-sprinter'));
    expect(s).toMatchObject({ zellen: zellen('m-anna', WOCHENTAGE) });
    // Zeitraum vertauscht eingegeben: wird sortiert, jede Spur behaelt ihre Wochentage
    s = reducer(s, { typ: 'bereichSetzen', von: '2026-12-17', bis: '2026-12-15' });
    expect(s).toMatchObject({
      von: '2026-12-15', bis: '2026-12-17', wochentage: [1, 2, 3], zellen: zellen('m-anna', WOCHENTAGE.slice(1, 4)),
    });
    // Wochentag-Schalter: vollstaendig wird rausgenommen, unvollstaendig ergaenzt
    const schalter = (tag: number) => ({ typ: 'wochentagToggle' as const, tag });
    s = reducer(s, schalter(2));
    expect(s).toMatchObject({ wochentage: [1, 3], zellen: zellen('m-anna', [WOCHENTAGE[1], WOCHENTAGE[3]]) });
    s = reducer(s, schalter(2));
    expect(s).toMatchObject({ wochentage: [1, 2, 3], zellen: zellen('m-anna', WOCHENTAGE.slice(1, 4)) });
    // Der letzte Wochentag bleibt — leeren gibt nur Abbrechen
    s = reducer(s, schalter(1));
    s = reducer(s, schalter(2));
    expect(s).toMatchObject({ wochentage: [3], zellen: zellen('m-anna', [WOCHENTAGE[3]]) });
    s = reducer(s, schalter(3));
    expect(s).toMatchObject({ zellen: zellen('m-anna', [WOCHENTAGE[3]]) });
    expect(gewaehlteSpuren(s)).toEqual(['m-anna']);
    expect(zelleGewaehlt(s, 'm-anna', WOCHENTAGE[3])).toBe(true);
    expect(zelleGewaehlt(s, 'm-anna', WOCHENTAGE[0])).toBe(false);
    expect(reducer(s, { typ: 'reset' })).toEqual({ modus: 'leer' });
  });

  it('malt eine andere Spur dazu, ohne den ersten Zeitraum zu verbiegen, und radiert ab gewaehlt', () => {
    let s = reducer({ modus: 'leer' }, { typ: 'auftragWaehlen', auftragId: 'a1', bereich: montag });
    s = reducer(s, haken('m-anna'));
    s = reducer(s, { typ: 'bereichSetzen', von: '2026-12-14', bis: '2026-12-15' });
    const malen = (entfernen: boolean) => ({
      typ: 'zellenMalen' as const, spurId: 'r-sprinter', von: '2026-12-17', bis: '2026-12-18', slot: 'tag' as const,
      entfernen,
    });
    s = reducer(s, malen(false));
    expect(s).toMatchObject({
      von: '2026-12-14', bis: '2026-12-18', wochentage: [0, 1, 3, 4],
      zellen: [...zellen('m-anna', MO_DI), ...zellen('r-sprinter', DO_FR)],
    });
    s = reducer(s, malen(true));
    expect(s).toMatchObject({ zellen: zellen('m-anna', MO_DI) });
  });

  it('malt Zellen auch ohne gewaehlten Auftrag und behaelt sie bei der Auftragswahl', () => {
    const malen = {
      typ: 'zellenMalen' as const, spurId: 'r-bagger', von: '2026-12-15', bis: '2026-12-16', slot: 'spaet' as const,
      entfernen: false,
    };
    let s = reducer({ modus: 'leer' }, malen);
    expect(s).toMatchObject({
      modus: 'zuweisen', auftragId: null, zellen: zellen('r-bagger', WOCHENTAGE.slice(1, 3)),
      von: '2026-12-15', bis: '2026-12-16', wochentage: [1, 2], slot: 'spaet',
    });
    s = reducer(s, { typ: 'auftragWaehlen', auftragId: 'a1', bereich: montag });
    expect(s).toMatchObject({ auftragId: 'a1', zellen: zellen('r-bagger', WOCHENTAGE.slice(1, 3)) });
    // Ein anderer Auftrag aus dem Dock startet neu
    s = reducer(s, { typ: 'auftragWaehlen', auftragId: 'a2', bereich: montag });
    expect(s).toMatchObject({ auftragId: 'a2', zellen: [] });
  });
});

describe('verlaufReducer', () => {
  const haken = (spurId: string) => ({ typ: 'spurToggle' as const, spurId, bereich: montag });

  it('nimmt jeden Schritt zurück, bis die Auswahl leer ist', () => {
    let v = verlaufReducer(LEER, { typ: 'auftragWaehlen', auftragId: 'a1', bereich: montag });
    v = verlaufReducer(v, haken('m-anna'));
    v = verlaufReducer(v, { typ: 'bereichSetzen', von: '2026-12-14', bis: '2026-12-15' });
    expect(v.state).toMatchObject({ auftragId: 'a1', zellen: zellen('m-anna', MO_DI) });
    v = verlaufReducer(v, { typ: 'rueckgaengig' });
    expect(v.state).toMatchObject({ zellen: zellen('m-anna', WOCHENTAGE) });
    v = verlaufReducer(v, { typ: 'rueckgaengig' });
    expect(v.state).toMatchObject({ auftragId: 'a1', zellen: [] });
    v = verlaufReducer(v, { typ: 'rueckgaengig' });
    expect(v.state).toEqual({ modus: 'leer' });
    // Nichts mehr zurückzunehmen: der leere Stand bleibt
    expect(verlaufReducer(v, { typ: 'rueckgaengig' })).toBe(v);
  });

  it('merkt sich Schritte, die nichts ändern, nicht', () => {
    const v = verlaufReducer(LEER, haken('m-anna'));
    expect(v.state).toMatchObject({ auftragId: null, zellen: zellen('m-anna', WOCHENTAGE) });
    expect(verlaufReducer(v, { typ: 'slotSetzen', slot: 'tag' })).toBe(v);
    expect(verlaufReducer(v, { typ: 'bereichSetzen', von: montag.von, bis: montag.bis })).toBe(v);
    expect(verlaufReducer(v, haken('m-anna')).state).toMatchObject({ zellen: [] });
  });
});

describe('reducer: Ablegen', () => {
  it('legt einen abgelegten Auftrag neben laufende Zellen desselben Auftrags', () => {
    const ablegen = (auftragId: string, spurId: string) => ({
      typ: 'auftragAblegen' as const, auftragId, spurId, bereich: doFr, slot: 'tag' as const, aufChip: false,
    });
    let s = reducer({ modus: 'leer' }, { typ: 'auftragWaehlen', auftragId: 'a1', bereich: montag });
    s = reducer(s, ablegen('a1', 'r-sprinter'));
    s = reducer(s, ablegen('a1', 'r-bagger'));
    expect(s).toMatchObject({
      auftragId: 'a1', zellen: [...zellen('r-bagger', DO_FR), ...zellen('r-sprinter', DO_FR)],
    });
    s = reducer(s, ablegen('a2', 'm-anna'));
    expect(s).toMatchObject({ auftragId: 'a2', zellen: zellen('m-anna', DO_FR) });
  });

  it('behält die Schicht der laufenden Auswahl — ein neuer Anfang nimmt die des Drops', () => {
    const ablegen = (slot: 'tag' | 'frueh', aufChip = false) => ({
      typ: 'auftragAblegen' as const, auftragId: 'a1', spurId: 'r-sprinter', bereich: doFr, slot, aufChip,
    });
    const laufend = reducer({ modus: 'leer' }, ablegen('tag'));
    expect(reducer(laufend, ablegen('frueh'))).toMatchObject({ slot: 'tag' });
    expect(reducer({ modus: 'leer' }, ablegen('frueh'))).toMatchObject({ slot: 'frueh' });
  });

  it('nimmt die Schicht, wenn der Drop gezielt auf einen vorhandenen Einsatz geht', () => {
    // Dieselbe Zelle wie vorher — ohne die Schicht des Ziels wäre der Drop ohne Wirkung.
    const laufend = reducer({ modus: 'leer' }, {
      typ: 'auftragAblegen', auftragId: 'a1', spurId: 'r-sprinter', bereich: doFr, slot: 'frueh', aufChip: false,
    });
    const aufChip = reducer(laufend, {
      typ: 'auftragAblegen', auftragId: 'a1', spurId: 'r-sprinter', bereich: doFr, slot: 'tag', aufChip: true,
    });
    expect(aufChip).not.toBe(laufend);
    expect(aufChip).toMatchObject({ slot: 'tag', zellen: zellen('r-sprinter', DO_FR) });
  });
});

describe('reducer: Muster des Serien-Dialogs', () => {
  const haken = (spurId: string) => ({ typ: 'spurToggle' as const, spurId, bereich: montag });

  it('setzt das Muster als Auswahl — dazu gehakte Zeilen tragen die Notiz mit', () => {
    const tage = WOCHENTAGE.slice(0, 3);
    const meilenstein = { [`m-anna|${WOCHENTAGE[1]}`]: 'Meilenstein: Dach dicht' };
    const s = reducer({ modus: 'leer' }, {
      typ: 'musterSetzen', auftragId: 'a1', zellen: zellen('m-anna', tage), bereich: montag, slot: 'frueh',
      notiz: 'Rohbau', zellNotizen: meilenstein,
    });
    if (s.modus !== 'zuweisen') throw new Error('Ein Muster führt immer in die Zuweisung');
    expect(s).toMatchObject({
      modus: 'zuweisen', auftragId: 'a1', zellen: zellen('m-anna', tage), ...montag, slot: 'frueh', notiz: 'Rohbau',
      zellNotizen: meilenstein,
    });
    const mitCem = reducer(s, haken('m-cem'));
    if (mitCem.modus !== 'zuweisen') throw new Error('Zuweisung bleibt Zuweisung');
    expect(mitCem).toMatchObject({ notiz: 'Rohbau', zellNotizen: meilenstein });
  });

  it('wirft Notiz und Meilenstein weg und lässt die Auswahl stehen', () => {
    const s = reducer({ modus: 'leer' }, {
      typ: 'musterSetzen', auftragId: 'a1', zellen: zellen('m-anna', WOCHENTAGE), bereich: montag, slot: 'tag',
      notiz: 'Rohbau', zellNotizen: { [`m-anna|${WOCHENTAGE[1]}`]: 'Meilenstein: Dach dicht' },
    });
    if (s.modus !== 'zuweisen') throw new Error('Ein Muster führt immer in die Zuweisung');
    const ohne = reducer(s, { typ: 'notizLoeschen' });
    if (ohne.modus !== 'zuweisen') throw new Error('Zuweisung bleibt Zuweisung');
    expect(ohne).toMatchObject({ modus: 'zuweisen', auftragId: 'a1', zellen: zellen('m-anna', WOCHENTAGE) });
    expect(ohne.notiz ?? null).toBeNull();
    expect(ohne.zellNotizen).toBeUndefined();
    // Ohne Notiz gibt es nichts zu tun — kein neues Objekt.
    expect(reducer(ohne, { typ: 'notizLoeschen' })).toBe(ohne);
  });
});
