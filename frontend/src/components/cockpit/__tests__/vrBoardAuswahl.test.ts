import { describe, expect, it } from 'vitest';
import { stationsAnzeige } from '../vrBoardAuswahl';
import { board } from './vrFixtures';

describe('stationsAnzeige', () => {
  it('nennt jede Station mit ihrer Zahl, so wie die Leiste im Raum', () => {
    expect(stationsAnzeige(null, board()).map(({ label, detail, aktiv }) => [label, detail, aktiv])).toEqual([
      ['Mitarbeiter', '2', false],
      ['Kolonnen', '2', false],
      ['Fahrzeuge', '1', false],
      ['Maschinen', '1', false],
      ['Baustellen & Aufträge', '2', false],
    ]);
  });

  it('führt die gewählte Station mit ihrer Position und hebt sie hervor', () => {
    expect(stationsAnzeige({ station: 'worker', index: 1 }, board())[0]).toEqual({
      key: 'worker',
      label: 'Mitarbeiter',
      detail: '2 / 2',
      aktiv: true,
    });
    expect(stationsAnzeige({ station: 'crew', index: -1 }, board())[1]).toMatchObject({
      detail: '2 im Überblick',
      aktiv: true,
    });
  });

  it('zählt ohne Board null', () => {
    expect(stationsAnzeige(null, null).map((station) => station.detail)).toEqual(['0', '0', '0', '0', '0']);
  });
});
