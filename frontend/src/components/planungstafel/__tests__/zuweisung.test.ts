import { describe, expect, it } from 'vitest';
import { isoWochentag, tageZwischen } from '../workbench/kalenderRaster';
import {
  ALLE_WOCHENTAGE, MONTAG_BIS_FREITAG, bereichKlemmen, reducer, type ZuweisenState,
} from '../workbench/zuweisung';
import {
  MAX_TAGE_ANFRAGE, anfragenBauen, gespeicherteZellen, konfliktJeZelle, verschiebenVorschau, zuweisungVorschau,
} from '../workbench/zuweisungVorschau';
import { board, einsatz, zeile, WOCHENTAGE } from './planerHelfer';

const MO_DI = WOCHENTAGE.slice(0, 2);
const DO_FR = WOCHENTAGE.slice(3);
const montag = { von: '2026-12-14', bis: '2026-12-18', wochentage: MONTAG_BIS_FREITAG };

function zellen(spurId: string, tage: string[]): string[] {
  return tage.map((d) => `${spurId}|${d}`);
}

function zuweisung(extra: Partial<ZuweisenState> = {}): ZuweisenState {
  return { modus: 'zuweisen', auftragId: 'a1', zellen: [], ...montag, slot: 'tag', ...extra };
}

describe('zuweisungVorschau', () => {
  const auftrag = {
    id: 'a1', nummer: '4711', name: 'Baustelle Nord', ort: 'Hamburg', kunde: 'Müller GmbH',
    status: 'aktiv', intern: false, start_datum: null, ende_datum: null, soll_stunden: 100,
    ist_stunden: 60, plan_stunden: 0, rest_stunden: 200, qualifikationen: [] as string[],
    geraete: [], mitarbeiter_zaehler: 0,
  };
  const anna = zeile('m-anna', 'Anna', {
    kolonne_id: 'k-a',
    abwesenheiten: [{ von_datum: '2026-12-16', bis_datum: '2026-12-17', typ: 'urlaub', typ_label: 'Urlaub' }],
  });
  const cem = zeile('m-cem', 'Cem', {
    kolonne_id: 'k-a',
    abwesenheiten: [{ von_datum: '2026-12-14', bis_datum: '2026-12-18', typ: 'urlaub', typ_label: 'Urlaub' }],
  });
  const sprinter = zeile('r-sprinter', 'Sprinter', { ressource_typ: 'fahrzeug', mitarbeiter_id: null });
  const bagger = zeile('r-bagger', 'Bagger', { ressource_typ: 'maschine', mitarbeiter_id: null });
  const voll = board({
    zeilen: [anna, cem], ressourcen_zeilen: [sprinter, bagger], auftrags_dock: [auftrag],
  });

  it('plant je Ziel einen Einsatz je Tag und ueberspringt genehmigte Abwesenheit', () => {
    const v = zuweisungVorschau(zuweisung({
      zellen: [...zellen('m-anna', WOCHENTAGE), ...zellen('r-sprinter', WOCHENTAGE), ...zellen('r-bagger', WOCHENTAGE)],
    }), voll);
    expect(v.posten).toHaveLength(13);
    expect(v.stunden).toBe(104);
    expect(v.uebersprungen).toEqual([
      { name: 'Anna', grund: 'Urlaub', datum: '2026-12-16' },
      { name: 'Anna', grund: 'Urlaub', datum: '2026-12-17' },
    ]);
    expect(v.anfragen).toHaveLength(1);
    expect(v.anfragen[0].request).toEqual({
      von: '2026-12-14', bis: '2026-12-18', slot: 'tag', auftrag_id: 'a1', maschine_id: null,
      wochentage: [0, 1, 2, 3, 4],
      ziele: [{ mitarbeiter_id: 'm-anna' }, { ressource_id: 'r-sprinter' }, { ressource_id: 'r-bagger' }],
    });
    expect(v.blockiert).toBe(false);
    expect(v.konflikte).toEqual([]);
  });

  it('erweitert eine Kolonne auf ihre Mitglieder und nennt fehlende', () => {
    const v = zuweisungVorschau(zuweisung({ zellen: zellen('kolonne:k-a', WOCHENTAGE) }), board({
      zeilen: [anna, cem], auftrags_dock: [auftrag],
    }));
    expect(v.posten).toHaveLength(3);
    expect(v.anfragen[0].request?.ziele).toEqual([{ kolonne_id: 'k-a' }]);
    expect(v.kolonneHinweis).toBe('Kolonne A: 1 von 2');
  });

  it('blockiert Kolonne zusammen mit einem ihrer Mitglieder', () => {
    const v = zuweisungVorschau(zuweisung({
      zellen: [...zellen('kolonne:k-a', WOCHENTAGE), ...zellen('m-anna', WOCHENTAGE)],
    }), voll);
    expect(v.konflikte.map((k) => [k.name, k.regel, k.datum])).toEqual([
      ['Anna', 'Doppelbelegung', '2026-12-14'], ['Anna', 'Doppelbelegung', '2026-12-15'],
      ['Anna', 'Doppelbelegung', '2026-12-18'],
    ]);
    expect(v.blockiert).toBe(true);
  });

  it('blockiert bei Ueberschneidung und Doppelbelegung, warnt bei Wegezeit', () => {
    const ben = zeile('m-ben', 'Ben', {
      einsaetze: [einsatz('e9', '2026-12-15', 'frueh', 'a2', 'Baustelle Süd', { mitarbeiter_id: 'm-ben' })],
    });
    const b = board({ zeilen: [ben], auftrags_dock: [auftrag] });
    const v = (slot: ZuweisenState['slot']) => zuweisungVorschau(
      zuweisung({ zellen: zellen('m-ben', ['2026-12-15']), slot }), b,
    );
    expect(v('spaet').konflikte).toEqual([{
      spurId: 'm-ben', name: 'Ben', regel: 'Wegezeit', text: 'Keine Wegezeit zu Baustelle Süd', hart: false,
      datum: '2026-12-15',
    }]);
    expect(v('spaet').blockiert).toBe(false);
    expect(v('tag').konflikte.map((k) => k.regel)).toEqual(['Überlappung']);
    expect(v('tag').blockiert).toBe(true);
    expect(v('frueh').konflikte.map((k) => k.regel)).toEqual(['Doppelbelegung']);
  });

  it('markiert je Zelle mit Regel und lesbarem Datum — ein harter Konflikt ueberstrahlt weiche', () => {
    const k = (spurId: string, regel: string, text: string, hart: boolean, datum: string | null) => ({
      spurId, name: spurId, regel, text, hart, datum,
    });
    expect([...konfliktJeZelle([
      k('r-sprinter', 'Wegezeit', 'Keine Wegezeit zu Baustelle Süd', false, '2026-12-15'),
      k('r-sprinter', 'Doppelbelegung', '2026-12-15 (tag)', true, '2026-12-15'),
      k('m-ben', 'Reststunden', 'Rest 4 h, geplant werden 8 h', false, null),
    ])]).toEqual([
      ['r-sprinter|2026-12-15', { hart: true, text: 'Doppelbelegung — 15.12 (tag)' }],
    ]);
    // Ohne Datum (z. B. Reststunden) gibt es keine Zelle — und keinen Eintrag.
    expect(konfliktJeZelle([k('m-ben', 'Reststunden', 'Rest 4 h', false, null)])).toHaveLength(0);
  });

  it('warnt, wenn mehr geplant wird als Reststunden, und bei fehlender Qualifikation', () => {
    const b = board({ auftrags_dock: [{ ...auftrag, rest_stunden: 8, qualifikationen: ['Kranführerschein'] }] });
    const v = zuweisungVorschau(
      zuweisung({ zellen: zellen('m-anna', WOCHENTAGE) }), { ...voll, auftrags_dock: b.auftrags_dock },
    );
    expect(v.konflikte.map((k) => k.regel)).toEqual(['Qualifikation', 'Reststunden']);
    expect(v.blockiert).toBe(false);
    expect(zuweisungVorschau(zuweisung(), b).anfragen).toEqual([]);
    const ohneAuftrag = zuweisungVorschau(
      zuweisung({ auftragId: null, zellen: zellen('m-anna', WOCHENTAGE) }), { ...voll, auftrags_dock: b.auftrags_dock },
    );
    expect(ohneAuftrag.anfragen[0].request).toBeNull();
  });

  it('plant trotz nur angezeigter Abwesenheit und meldet sie als Hinweis', () => {
    const dana = zeile('m-dana', 'Dana', {
      abwesenheiten: [{
        von_datum: '2026-12-16', bis_datum: '2026-12-17', typ: 'urlaub', typ_label: 'Urlaub', genehmigt: false,
      }],
    });
    const v = zuweisungVorschau(
      zuweisung({ zellen: zellen('m-dana', WOCHENTAGE) }), board({ zeilen: [dana], auftrags_dock: [auftrag] }),
    );
    expect(v.posten).toHaveLength(5);
    expect(v.uebersprungen).toEqual([]);
    expect(v.blockiert).toBe(false);
    expect(v.konflikte.map((k) => [k.regel, k.text, k.datum])).toEqual([
      ['Abwesenheit', 'Urlaub 2026-12-16–2026-12-17 (noch nicht genehmigt)', '2026-12-16'],
      ['Abwesenheit', 'Urlaub 2026-12-16–2026-12-17 (noch nicht genehmigt)', '2026-12-17'],
    ]);
  });

  it('sperrt eine Kolonne, deren Mitglieder der Tafel-Filter ausblendet', () => {
    const v = zuweisungVorschau(zuweisung({ zellen: zellen('kolonne:k-a', WOCHENTAGE) }), board({
      zeilen: [anna], auftrags_dock: [auftrag],
      optionen: { ...board().optionen, kolonnen: [{ id: 'k-a', name: 'Kolonne A', mitglieder_zaehler: 3 }] },
    }));
    expect(v.blockiert).toBe(true);
    expect(v.konflikte).toEqual([{
      spurId: 'kolonne:k-a', name: 'Kolonne A', regel: 'Tafel-Filter', hart: true, datum: '2026-12-14',
      text: '2 Mitglieder nicht sichtbar — Vorschau unvollständig, Filter aufheben',
    }]);
    expect(v.kolonneHinweis).toBe('Kolonne A: 1 von 3');
  });

  it('nennt den Grund, wenn ein Einsatz auf eine Kolonne gezogen wird', () => {
    const v = verschiebenVorschau({
      modus: 'verschieben', einsatz: einsatz('e1', '2026-12-14', 'tag', 'a1', 'Baustelle Nord', { mitarbeiter_id: 'm-anna' }),
      zielSpurId: 'kolonne:k-a', zielDatum: '2026-12-15', slot: 'tag',
    }, board({ zeilen: [anna, cem], auftrags_dock: [auftrag] }));
    expect(v.blockiert).toBe(true);
    expect(v.konflikte.map((k) => [k.regel, k.hart])).toEqual([['Nicht möglich', true]]);
  });

  it('nimmt nach einem Teil-Erfolg nur die gespeicherten Zeiträume aus der Auswahl', () => {
    const state = zuweisung({ zellen: [...zellen('m-anna', MO_DI), ...zellen('r-sprinter', DO_FR)] });
    const anfragen = anfragenBauen(state, voll);
    expect(anfragen.map((a) => a.von)).toEqual(['2026-12-14', '2026-12-17']);
    const rest = reducer(state, { typ: 'zellenWeg', zellen: gespeicherteZellen(anfragen, 1) });
    expect(rest).toMatchObject({ modus: 'zuweisen', auftragId: 'a1', zellen: zellen('r-sprinter', DO_FR) });
    // Ist alles gespeichert, bleibt eine leere Auswahl — nicht der alte Stand.
    const leer = reducer(state, { typ: 'zellenWeg', zellen: gespeicherteZellen(anfragen, 2) });
    expect(leer).toMatchObject({ modus: 'zuweisen', zellen: [] });
  });

  it('klemmt den Zeitraum auf den Horizont der Tafel', () => {
    const tage = { wochentage: MONTAG_BIS_FREITAG };
    expect(bereichKlemmen({ von: '2026-12-01', bis: '2027-01-31', ...tage }, '2026-12-14', '2026-12-27'))
      .toEqual({ von: '2026-12-14', bis: '2026-12-27', ...tage });
    expect(bereichKlemmen({ von: '2026-12-16', bis: '2026-12-17', ...tage }, '2026-12-14', '2026-12-27'))
      .toEqual({ von: '2026-12-16', bis: '2026-12-17', ...tage });
    expect(bereichKlemmen({ von: '2027-01-04', bis: '2027-01-08', ...tage }, '2026-12-14', '2026-12-27')).toBeNull();
  });

  it('zerlegt ungleiche Zeiträume in getrennte Anfragen — nichts wächst zusammen', () => {
    const v = zuweisungVorschau(zuweisung({
      zellen: [...zellen('m-anna', MO_DI), ...zellen('r-sprinter', DO_FR)],
    }), voll);
    expect(v.posten.map((p) => [p.name, p.datum])).toEqual([
      ['Anna', '2026-12-14'], ['Anna', '2026-12-15'], ['Sprinter', '2026-12-17'], ['Sprinter', '2026-12-18'],
    ]);
    const kopf = { slot: 'tag', auftrag_id: 'a1', maschine_id: null } as const;
    expect(v.anfragen.map((a) => a.request)).toEqual([
      { ...kopf, von: '2026-12-14', bis: '2026-12-15', wochentage: [0, 1], ziele: [{ mitarbeiter_id: 'm-anna' }] },
      { ...kopf, von: '2026-12-17', bis: '2026-12-18', wochentage: [3, 4], ziele: [{ ressource_id: 'r-sprinter' }] },
    ]);
  });

  it('laesst ein Wochentag-Muster eine Anfrage bleiben und teilt Luecken auf', () => {
    const moMi = [WOCHENTAGE[0], WOCHENTAGE[2]];
    const muster = zuweisungVorschau(zuweisung({
      zellen: [...zellen('m-anna', moMi), ...zellen('r-sprinter', moMi)],
    }), voll);
    expect(muster.anfragen).toHaveLength(1);
    expect(muster.anfragen[0].wochentage).toEqual([0, 2]);

    const luecke = zuweisungVorschau(zuweisung({
      zellen: zellen('m-anna', ['2026-12-14', '2026-12-15', '2026-12-21', '2026-12-22', '2026-12-23']),
    }), voll);
    expect(luecke.anfragen.map((a) => [a.von, a.bis, a.wochentage])).toEqual([
      ['2026-12-14', '2026-12-15', ALLE_WOCHENTAGE], ['2026-12-21', '2026-12-23', ALLE_WOCHENTAGE],
    ]);
    expect(luecke.posten).toHaveLength(5);
  });
});

describe('anfragenBauen: Serie und Phase aus dem Dialog', () => {
  const b = board({ zeilen: [zeile('m-anna', 'Anna'), zeile('m-cem', 'Cem')] });
  const meilenstein = { 'm-anna|2026-12-16': 'Meilenstein: Dach dicht', 'm-cem|2026-12-16': 'Meilenstein: Dach dicht' };

  it('trägt die Notiz der Auswahl an jede Anfrage — und keine, wenn keine gesetzt ist', () => {
    const beide = [...zellen('m-anna', WOCHENTAGE), ...zellen('m-cem', WOCHENTAGE)];
    const [mit] = anfragenBauen(zuweisung({ zellen: beide, notiz: 'Rohbau' }), b);
    expect(mit.request).toMatchObject({
      von: '2026-12-14', bis: '2026-12-18', notiz: 'Rohbau', ziele: [{ mitarbeiter_id: 'm-anna' }, { mitarbeiter_id: 'm-cem' }],
    });
    const [ohne] = anfragenBauen(zuweisung({ zellen: beide }), b);
    expect('notiz' in ohne.request!).toBe(false);
  });

  it('schickt den Meilensteintag als eigene Anfrage — die Phase bleibt ein Wochentag-Muster mit Lücke', () => {
    const a = anfragenBauen(zuweisung({
      zellen: [...zellen('m-anna', WOCHENTAGE), ...zellen('m-cem', WOCHENTAGE)],
      notiz: 'Rohbau', zellNotizen: meilenstein,
    }), b);
    expect(a.map((x) => [x.von, x.bis, x.wochentage, x.request?.notiz])).toEqual([
      ['2026-12-14', '2026-12-18', [0, 1, 3, 4], 'Rohbau'],
      ['2026-12-16', '2026-12-16', [2], 'Meilenstein: Dach dicht'],
    ]);
    expect(a[1].request?.ziele).toEqual([{ mitarbeiter_id: 'm-anna' }, { mitarbeiter_id: 'm-cem' }]);
  });

  it('teilt ein Vierteljahr am Monatsanfang — der Endpunkt nimmt höchstens 63 Tage je Anfrage', () => {
    const wochentage = tageZwischen('2026-12-14', '2027-03-14').filter((d) => isoWochentag(d) < 5);
    const a = anfragenBauen(
      zuweisung({ von: '2026-12-14', bis: '2027-03-14', zellen: zellen('m-anna', wochentage) }), b,
    );
    expect(a.map((x) => [x.von, x.bis])).toEqual([
      ['2026-12-14', '2026-12-31'], ['2027-01-01', '2027-01-31'], ['2027-02-01', '2027-02-28'], ['2027-03-01', '2027-03-12'],
    ]);
    for (const x of a) expect(tageZwischen(x.von, x.bis).length).toBeLessThanOrEqual(MAX_TAGE_ANFRAGE);
    expect(a.flatMap((x) => x.tage)).toEqual(wochentage);
  });
});
