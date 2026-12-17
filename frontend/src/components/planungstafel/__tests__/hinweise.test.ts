import { describe, expect, it } from 'vitest';
import { board, einsatz, zeile } from './planerHelfer';
import type { KonfliktOut } from '../../../services/planungstafelService';
import { badgesBauen } from '../workbench/hinweise';

const TAG = '2026-12-14';

function konflikt(typ: KonfliktOut['typ'], slot: string, text: string, hart?: boolean): KonfliktOut {
  return { typ, mitarbeiter_id: null, datum: TAG, slot, text, hart };
}

describe('Badges der Tafel (Slice 2)', () => {
  it('legt die Wegezeit an den Einsatz des Konflikts — Tag und Schicht müssen passen', () => {
    const frueh = einsatz('e1', TAG, 'frueh', 'a1', 'Baustelle Nord');
    const spaet = einsatz('e2', TAG, 'spaet', 'a1', 'Baustelle Nord');
    const z = zeile('m-anna', 'Anna', {
      einsaetze: [frueh, spaet],
      konflikte: [konflikt('wegezeit', 'frueh', 'Wegezeit knapp', false)],
    });
    const karte = badgesBauen(board({ zeilen: [z] }), []);
    expect(karte.get('e1')).toEqual([{ typ: 'wegezeit', text: 'Wegezeit knapp', hart: false }]);
    expect(karte.get('e2')).toBeUndefined();
  });

  it('nimmt Qualifikation hart und Horizont weich — je Einsatz nur ein Badge je Typ', () => {
    const e1 = einsatz('e1', TAG, 'frueh', null, null);
    const z = zeile('m-anna', 'Anna', { einsaetze: [e1] });
    const karte = badgesBauen(board({ zeilen: [z] }), [
      { typ: 'qualifikation', einsatz_id: 'e1', text: 'Bedienpflicht fehlt' },
      { typ: 'qualifikation', einsatz_id: 'e1', text: 'Bedienpflicht fehlt' },
      { typ: 'horizont', einsatz_id: 'e1', text: 'Außerhalb des Horizonts' },
    ]);
    expect(karte.get('e1')).toEqual([
      { typ: 'qualifikation', text: 'Bedienpflicht fehlt', hart: true },
      { typ: 'horizont', text: 'Außerhalb des Horizonts', hart: false },
    ]);
  });

  it('ordnet ein hartes Badge vor das weiche — auch wenn die Wegezeit zuerst kam', () => {
    const e1 = einsatz('e1', TAG, 'tag', null, null);
    const z = zeile('m-ben', 'Ben', {
      einsaetze: [e1],
      konflikte: [konflikt('wegezeit', 'tag', 'Wegezeit knapp', false)],
    });
    const karte = badgesBauen(board({ zeilen: [z] }), [
      { typ: 'qualifikation', einsatz_id: 'e1', text: 'Bedienpflicht fehlt' },
    ]);
    expect(karte.get('e1')?.map((b) => b.typ)).toEqual(['qualifikation', 'wegezeit']);
  });

  it('überspringt einen Wegezeit-Konflikt ohne passenden Einsatz', () => {
    const z = zeile('m-anna', 'Anna', {
      konflikte: [konflikt('wegezeit', 'nacht', 'Wegezeit knapp', false)],
    });
    expect(badgesBauen(board({ zeilen: [z] }), []).size).toBe(0);
  });

  it('ließt eine leere Karte leer, wenn es weder Konflikte noch Hinweise gibt', () => {
    const z = zeile('m-anna', 'Anna', { konflikte: [konflikt('doppelbelegung', 'frueh', 'Doppelt', true)] });
    const karte = badgesBauen(board({ zeilen: [z] }), []);
    // Doppelbelegung ist kein Badge-Typ — der Konflikt bleibt Dreieck der Zelle.
    expect(karte.size).toBe(0);
  });
});