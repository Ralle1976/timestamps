import { describe, expect, it } from 'vitest';
import { filterAusAnsicht } from '../ansichtFilter';

describe('filterAusAnsicht', () => {
  it('lässt eine Ansicht ohne Filter unangetastet', () => {
    expect(filterAusAnsicht({ zoom: 'woche' })).toBeUndefined();
    expect(filterAusAnsicht(null)).toBeUndefined();
  });

  it('gibt gültige Filter unverändert zurück', () => {
    const filter = { status: 'geplant', abteilung: 'Montage' };
    expect(filterAusAnsicht({ filter })).toBe(filter);
  });

  it('entfernt den entfallenen Status „abwesend“ und hält die übrigen Filter', () => {
    expect(
      filterAusAnsicht({ filter: { status: 'abwesend', kolonne_id: 'k-1', nur_konflikte: true } }),
    ).toEqual({ kolonne_id: 'k-1', nur_konflikte: true });
  });

  it('wirft jeden Status raus, den das Board nicht kennt', () => {
    expect(filterAusAnsicht({ filter: { status: 'entwurf' } })).toEqual({});
    expect(filterAusAnsicht({ filter: { status: 'abgesagt', auftrag_id: 'a-1' } })).toEqual({
      status: 'abgesagt', auftrag_id: 'a-1',
    });
  });

  it('übersteht einen kaputten Filter, statt die Seite zu lahmen', () => {
    expect(filterAusAnsicht({ filter: null })).toBeUndefined();
    expect(filterAusAnsicht({ filter: 'abwesend' })).toBeUndefined();
    expect(filterAusAnsicht({ filter: ['geplant'] })).toBeUndefined();
  });
});
