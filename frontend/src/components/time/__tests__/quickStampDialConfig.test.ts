import { readFileSync } from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import {
  ALL_ACTIONS,
  DEFAULT_ACTIONS_BY_MODUS,
  dialStamp,
  ruhezeitHinweis,
  visibleDialActions,
} from '../quickStampDialConfig';
import type { DialActionDef, DialActionId } from '../quickStampDialConfig';
import { deriveCurrentStatus } from '../../../utils';
import type { ClockStatus } from '../../../utils';
import type { TimeEntryType, ZeitEntry } from '../../../types';

type Modus = DialActionDef['allowedModi'][number];

/** Wie die Komponente: Aktionen des Erfassungsmodus, Kolonne nur fuer Kolonnenfuehrer. */
function verfuegbar(modus: Modus, kolonnenfuehrer = false): DialActionDef[] {
  return ALL_ACTIONS.filter((a) => a.allowedModi.includes(modus) && (!a.kolonneOnly || kolonnenfuehrer));
}

const ids = (aktionen: DialActionDef[]): DialActionId[] => aktionen.map((a) => a.id);

const KOMMEN_GEHEN = verfuegbar('kommen_gehen');
const STANDARD = DEFAULT_ACTIONS_BY_MODUS.kommen_gehen;
const STATUSSE: readonly ClockStatus[] = ['checked_out', 'checked_in', 'on_break'];

describe('dialStamp', () => {
  it('sendet Pause Ende nur in der Pause, sonst Pause starten', () => {
    expect(dialStamp('pause', 'on_break')).toBe('pause_ende');
    expect(dialStamp('pause', 'checked_in')).toBe('pause_start');
    expect(dialStamp('pause', 'checked_out')).toBe('pause_start');
  });

  it('gibt fuer reine Navigation keinen Stempel', () => {
    for (const id of ['auftrag', 'fahrt', 'vortag', 'kolonne'] as const) {
      expect(dialStamp(id, 'checked_in')).toBeNull();
    }
  });
});

describe('visibleDialActions — Schnellwahl-Kreis folgt dem Stempel-Gate (#94)', () => {
  it('bietet nur die Stempel, die das Gate im Zustand annimmt', () => {
    expect(ids(visibleDialActions(KOMMEN_GEHEN, STANDARD, 'checked_out', false))).toEqual([
      'kommen',
      'dienstgang',
      'vortag',
    ]);
    expect(ids(visibleDialActions(KOMMEN_GEHEN, STANDARD, 'checked_in', false))).toEqual([
      'pause',
      'dienstgang',
      'gehen',
      'vortag',
    ]);
    expect(ids(visibleDialActions(KOMMEN_GEHEN, STANDARD, 'on_break', false))).toEqual([
      'pause',
      'gehen',
      'vortag',
    ]);
  });

  it('blendet Arbeitsaufnahme in der ArbZG-§5-Ruhezeit aus, Feierabend bleibt', () => {
    expect(ids(visibleDialActions(KOMMEN_GEHEN, STANDARD, 'checked_out', true))).toEqual(['vortag']);
    expect(ids(visibleDialActions(KOMMEN_GEHEN, STANDARD, 'on_break', true))).toEqual([
      'gehen',
      'vortag',
    ]);
    expect(ids(visibleDialActions(KOMMEN_GEHEN, STANDARD, 'checked_in', true))).toEqual([
      'pause',
      'gehen',
      'vortag',
    ]);
  });

  it('fasst die Auswahl ein, zeigt aber nie einen abgelehnten Stempel und nie nichts', () => {
    expect(ids(visibleDialActions(KOMMEN_GEHEN, ['gehen', 'vortag'], 'checked_in', false))).toEqual([
      'gehen',
      'vortag',
    ]);
    expect(ids(visibleDialActions(KOMMEN_GEHEN, ['gehen', 'pause'], 'checked_out', false))).toEqual([
      'kommen',
      'dienstgang',
      'vortag',
    ]);
    expect(ids(visibleDialActions(KOMMEN_GEHEN, [], 'on_break', false))).toEqual([
      'pause',
      'gehen',
      'vortag',
    ]);
  });

  it('bietet ohne bekannten Zustand keinen Stempel, nur Navigation', () => {
    for (const status of [null, undefined]) {
      expect(ids(visibleDialActions(KOMMEN_GEHEN, STANDARD, status, false))).toEqual(['vortag']);
    }
  });

  it('laesst reine Navigation in allen Modi unangetastet', () => {
    for (const status of STATUSSE) {
      expect(
        ids(
          visibleDialActions(
            verfuegbar('auftragsbezogen'),
            DEFAULT_ACTIONS_BY_MODUS.auftragsbezogen,
            status,
            true
          )
        )
      ).toEqual(['auftrag', 'fahrt', 'vortag']);
      expect(
        ids(visibleDialActions(verfuegbar('kolonne', true), DEFAULT_ACTIONS_BY_MODUS.kolonne, status, true))
      ).toEqual(['auftrag', 'fahrt', 'vortag', 'kolonne']);
    }
  });
});

describe('ruhezeitHinweis', () => {
  it('nennt das Ende der Ruhezeit in der Zeitzone des Mandanten', () => {
    expect(ruhezeitHinweis('2026-12-18T04:12:00Z', 'Europe/Berlin')).toBe(
      'Ruhezeit bis 05:12 — Stempeln gesperrt'
    );
    expect(ruhezeitHinweis('2026-12-18T04:12:00Z', 'UTC')).toBe('Ruhezeit bis 04:12 — Stempeln gesperrt');
  });

  it('bleibt ohne oder mit unlesbarem Ende bei der gesetzlichen Begründung', () => {
    for (const wert of [null, undefined, '', 'kein-datum']) {
      expect(ruhezeitHinweis(wert, 'Europe/Berlin')).toBe('Gesetzliche Ruhezeit — Stempeln gesperrt');
    }
    expect(ruhezeitHinweis('2026-12-18T04:12:00Z', 'Mars/Olymp')).toBe(
      'Gesetzliche Ruhezeit — Stempeln gesperrt'
    );
  });
});

describe('Paritaet mit dem Backend-Gate', () => {
  // Reads the Python sources: needs the monorepo checkout (frontend + backend).
  const BACKEND = '../../../../../backend/app';
  /** Stempel, die der Kreis mit allen Aktionen im Zustand sendet. */
  const stempel = (status: ClockStatus, ruhezeit: boolean): string[] =>
    [
      ...new Set(
        visibleDialActions(KOMMEN_GEHEN, ids(KOMMEN_GEHEN), status, ruhezeit)
          .map((a) => dialStamp(a.id, status))
          .filter((typ): typ is TimeEntryType => typ !== null)
      ),
    ].sort();

  it('deckt sich je Zustand mit _ERLAUBTE_FOLGETYPEN (clockin_service.py, #90)', () => {
    const quelle = readFileSync(path.resolve(import.meta.dirname, BACKEND, 'services/clockin_service.py'), 'utf8');
    // Bis zur schließenden Klammer in Zeilenanfang - die Zeilen enthalten selbst frozenset({...}).
    const tabelle = quelle.match(/_ERLAUBTE_FOLGETYPEN = \{[\s\S]*?^\}/m)?.[0] ?? '';
    const zeilen = [...tabelle.matchAll(/(None|"\w+"): frozenset\(\{([^}]*)\}\)/g)];
    expect(zeilen.length).toBeGreaterThan(0);

    for (const [, letzter, werte] of zeilen) {
      const typ = letzter.replace(/"/g, '');
      const eintrag: ZeitEntry[] =
        letzter === 'None' ? [] : [{ id: 'e1', typ: typ as TimeEntryType, timestamp: '2026-12-17T08:00:00Z' }];
      const erlaubt = [...werte.matchAll(/"(\w+)"/g)].map((m) => m[1]).sort();
      expect(stempel(deriveCurrentStatus(eintrag), false), `nach ${letzter}`).toEqual(erlaubt);
    }
  });

  it('Arbeitsaufnahme ist dieselbe wie ARBEITSAUFNAHME_TYPEN (schichtpaarung.py, ArbZG §5)', () => {
    const quelle = readFileSync(path.resolve(import.meta.dirname, BACKEND, 'utils/schichtpaarung.py'), 'utf8');
    const definitionen = quelle.match(/^(?:SCHICHTBEGINN_TYPEN|ARBEITSAUFNAHME_TYPEN) = .*$/gm) ?? [];
    const backend = [
      ...new Set(definitionen.flatMap((zeile) => [...zeile.matchAll(/"(\w+)"/g)].map((m) => m[1]))),
    ].sort();
    expect(backend.length).toBeGreaterThan(0);

    const frontend = [
      ...new Set(
        STATUSSE.flatMap((s) => stempel(s, false).filter((t) => !stempel(s, true).includes(t)))
      ),
    ].sort();
    expect(frontend).toEqual(backend);
  });
});
