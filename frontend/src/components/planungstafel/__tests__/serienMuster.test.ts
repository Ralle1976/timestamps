import { describe, expect, it } from 'vitest';
import { amMonatsanfangTeilen, monatDanach, tageZwischen } from '../workbench/kalenderRaster';
import { MEILENSTEIN, phasenNotizen, serienTage, type SerienRegeln } from '../workbench/serienMuster';
import { MONTAG_BIS_FREITAG } from '../workbench/zuweisung';

const WOCHE: SerienRegeln = {
  von: '2026-12-07', bis: '2026-12-13', wochentage: MONTAG_BIS_FREITAG, ausnahmen: [], feiertagsRegel: 'auslassen',
};

describe('serienTage', () => {
  it('plant Mo–Fr eines Zeitraums, nicht aber Wochenende und Ausnahmetage', () => {
    expect(serienTage({ ...WOCHE, ausnahmen: ['2026-12-09'] }, {})).toEqual([
      '2026-12-07', '2026-12-08', '2026-12-10', '2026-12-11',
    ]);
  });

  it('lässt Feiertage aus oder plant sie trotzdem', () => {
    // Heiligabend (Do) und der zweite Weihnachtstag (Fr) liegen im Muster.
    const woche = { ...WOCHE, von: '2026-12-21', bis: '2026-12-27' };
    const feiertage = { '2026-12-24': 'Heiligabend', '2026-12-25': '2. Weihnachtstag' };
    expect(serienTage({ ...woche, feiertagsRegel: 'auslassen' }, feiertage)).toEqual([
      '2026-12-21', '2026-12-22', '2026-12-23',
    ]);
    expect(serienTage({ ...woche, feiertagsRegel: 'trotzdem' }, feiertage)).toEqual([
      '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-24', '2026-12-25',
    ]);
  });

  it('schiebt einen Feiertag auf den nächsten Werktag — der liegt oft schon im Muster', () => {
    expect(serienTage({ ...WOCHE, feiertagsRegel: 'naechster_werktag' }, { '2026-12-08': 'Dienstag' })).toEqual([
      '2026-12-07', '2026-12-09', '2026-12-10', '2026-12-11',
    ]);
    // Ausnahmetag überspringen, ein Tag weiter im Muster landen.
    expect(serienTage(
      { ...WOCHE, feiertagsRegel: 'naechster_werktag', ausnahmen: ['2026-12-09'] },
      { '2026-12-08': 'Dienstag' },
    )).toEqual(['2026-12-07', '2026-12-10', '2026-12-11']);
  });

  it('fasst zwei Feiertage hinter einander auf denselben Werktag', () => {
    const tage = serienTage(
      { von: '2026-12-21', bis: '2026-12-30', wochentage: MONTAG_BIS_FREITAG, ausnahmen: [], feiertagsRegel: 'naechster_werktag' },
      { '2026-12-24': 'Heiligabend', '2026-12-25': '2. Weihnachtstag' },
    );
    expect(tage).toEqual(['2026-12-21', '2026-12-22', '2026-12-23', '2026-12-28', '2026-12-29', '2026-12-30']);
  });

  it('lässt einen Feiertag weg, hinter dem bis zum Ende der Serie kein Werktag mehr liegt', () => {
    // Freitag ist Feiertag, Samstag/Sonntag zählen nicht — der Montag liegt außerhalb.
    expect(serienTage({ ...WOCHE, feiertagsRegel: 'naechster_werktag' }, { '2026-12-11': 'Freitag' })).toEqual([
      '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10',
    ]);
  });
});

describe('phasenNotizen', () => {
  it('gibt der Phase einen Namen an jeder Zelle — ohne Meilenstein ohne Eigenheiten', () => {
    expect(phasenNotizen(['m-anna', 'r-sprinter'], '  Rohbau ', null)).toEqual({ notiz: 'Rohbau', zellNotizen: {} });
  });

  it('setzt den Meilenstein auf die Zellen am Stichtag, eine je Ressource', () => {
    const n = phasenNotizen(['m-anna', 'r-sprinter'], 'Rohbau', { datum: '2026-12-09', text: ' Dach dicht ' });
    expect(n.notiz).toBe('Rohbau');
    expect(n.zellNotizen).toEqual({
      'm-anna|2026-12-09': 'Meilenstein: Dach dicht',
      'r-sprinter|2026-12-09': 'Meilenstein: Dach dicht',
    });
    expect(Object.values(n.zellNotizen)[0].startsWith(MEILENSTEIN)).toBe(true);
  });
});

describe('amMonatsanfangTeilen', () => {
  it('lässt kurze Zeiträume ungeteilt — bis 63 Tage nimmt der Endpunkt eine Anfrage', () => {
    expect(tageZwischen('2026-12-14', '2027-02-14')).toHaveLength(63);
    expect(amMonatsanfangTeilen('2026-12-14', '2027-02-14', 63)).toEqual([['2026-12-14', '2027-02-14']]);
  });

  it('teilt am Monatsanfang, sobald der Zeitraum zu lang ist', () => {
    expect(amMonatsanfangTeilen('2026-12-14', '2027-03-14', 63)).toEqual([
      ['2026-12-14', '2026-12-31'],
      ['2027-01-01', '2027-01-31'],
      ['2027-02-01', '2027-02-28'],
      ['2027-03-01', '2027-03-14'],
    ]);
    expect(monatDanach('2027-12-01')).toBe('2028-01-01');
  });

  it('beginnt am Monatsanfang ohne leeres erste Stück', () => {
    expect(amMonatsanfangTeilen('2027-01-01', '2027-03-15', 63)).toEqual([
      ['2027-01-01', '2027-01-31'],
      ['2027-02-01', '2027-02-28'],
      ['2027-03-01', '2027-03-15'],
    ]);
  });
});
