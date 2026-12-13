import { describe, expect, it } from 'vitest';
import {
  addDays,
  bloeckeFuerTag,
  formatStunden,
  monthGrid,
  monthsInRange,
  parseLocalDate,
  standardAnsicht,
  startOfWeek,
  tageImZeitraum,
  toIsoDate,
  weeksIntersecting,
} from '../kalender';
import type { ZeitEntry } from '../../types';

function entry(typ: ZeitEntry['typ'], zeit: string): ZeitEntry {
  return { id: `${typ}-${zeit}`, typ, timestamp: zeit };
}

describe('Kalendergrenzen', () => {
  it('Wochen beginnen montags', () => {
    // 2026-11-01 ist ein Sonntag -> Wochenstart 26.10.
    expect(toIsoDate(startOfWeek(new Date(2026, 10, 1)))).toBe('2026-10-26');
    expect(toIsoDate(startOfWeek(new Date(2026, 10, 2)))).toBe('2026-11-02');
    expect(toIsoDate(startOfWeek(new Date(2026, 10, 8)))).toBe('2026-11-02');
  });

  it('parseLocalDate/toIsoDate bleiben im lokalen Tag', () => {
    expect(toIsoDate(parseLocalDate('2026-11-28'))).toBe('2026-11-28');
    expect(toIsoDate(addDays(parseLocalDate('2026-11-28'), 1))).toBe('2026-11-29');
  });

  it('weeksIntersecting deckt 01.11.–28.12. vollständig ab', () => {
    const wochen = weeksIntersecting(parseLocalDate('2026-11-01'), parseLocalDate('2026-12-28'));
    // 01.11. ist Sonntag: erste Woche startet 26.10., letzte endet 03.01.
    expect(toIsoDate(wochen[0][0])).toBe('2026-10-26');
    expect(toIsoDate(wochen[wochen.length - 1][6])).toBe('2027-01-03');
    // Jede Woche hat sieben Tage und ist lückenlos.
    for (let i = 1; i < wochen.length; i += 1) {
      expect(toIsoDate(addDays(wochen[i - 1][6], 1))).toBe(toIsoDate(wochen[i][0]));
    }
  });

  it('monthGrid liefert alle Monatstage, Montag zuerst', () => {
    const raster = monthGrid(2026, 10); // November 2026
    const tage = raster.flat().filter((tag): tag is Date => tag !== null);
    expect(tage).toHaveLength(30);
    expect(tage[0].getDate()).toBe(1);
    expect(tage[tage.length - 1].getDate()).toBe(30);
    for (const woche of raster) {
      expect(woche).toHaveLength(7);
    }
  });

  it('monthsInRange schneidet alle berührten Monate', () => {
    const monate = monthsInRange(parseLocalDate('2026-11-15'), parseLocalDate('2027-01-02'));
    expect(monate.map((m) => `${m.jahr}-${m.monat}`)).toEqual(['2026-10', '2026-11', '2027-0']);
  });
});

describe('Zeitblöcke einer Tagesansicht', () => {
  it('paart kommen→gehen und Pausen', () => {
    const bloecke = bloeckeFuerTag([
      entry('kommen', '2026-11-02T08:00:00'),
      entry('pause_start', '2026-11-02T12:00:00'),
      entry('pause_ende', '2026-11-02T12:30:00'),
      entry('gehen', '2026-11-02T16:30:00'),
    ]);
    expect(bloecke).toHaveLength(2);
    expect(bloecke[0]).toMatchObject({ art: 'arbeit', startMin: 480, endeMin: 990 });
    expect(bloecke[1]).toMatchObject({ art: 'pause', startMin: 720, endeMin: 750 });
  });

  it('zeichnet eine offene Schicht als offenen Block', () => {
    const bloecke = bloeckeFuerTag(
      [entry('kommen', '2026-11-02T08:00:00')],
      new Date('2026-11-02T10:00:00')
    );
    expect(bloecke).toHaveLength(1);
    expect(bloecke[0]).toMatchObject({ art: 'offen', startMin: 480, endeMin: 600 });
  });

  it('ignoriert ein gehen ohne kommen', () => {
    expect(bloeckeFuerTag([entry('gehen', '2026-11-02T16:00:00')])).toEqual([]);
  });
});

describe('formatStunden', () => {
  it('nutzt deutsches Dezimalkomma', () => {
    expect(formatStunden(8 * 3600)).toBe('8,00 h');
    expect(formatStunden(7.5 * 3600)).toBe('7,50 h');
  });
});

describe('Ansichten und Zeitraum (MS 11)', () => {
  it('startet fuer die Verwaltung in der Team-Ansicht, sonst in der Woche', () => {
    expect(standardAnsicht('admin')).toBe('team');
    expect(standardAnsicht('kolonnenführer')).toBe('team');
    expect(standardAnsicht('mitarbeiter')).toBe('woche');
    expect(standardAnsicht('projektleiter')).toBe('woche');
    expect(standardAnsicht(undefined)).toBe('woche');
  });

  it('listet jeden Tag des Zeitraums', () => {
    expect(tageImZeitraum('2026-12-01', '2026-12-03')).toEqual([
      '2026-12-01',
      '2026-12-02',
      '2026-12-03',
    ]);
    expect(tageImZeitraum('2026-12-01', '2026-12-01')).toEqual(['2026-12-01']);
    expect(tageImZeitraum('2026-12-03', '2026-12-01')).toEqual([]);
  });
});
