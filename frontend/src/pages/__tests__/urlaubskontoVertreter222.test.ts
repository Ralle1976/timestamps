import { describe, expect, it } from 'vitest';
import type { Urlaubskonto } from '../../services/urlaubskontoService';
import { vertreterAnzeige, vertreterLabel, vertreterOptionen } from '../urlaubskontoUtils';

// Regression #222: Ein ausgeschiedener Vertreter fehlt in der Auswahl der aktiven
// Mitarbeiter. Das Select zeigte „kein Vertreter“, gespeichert wurde trotzdem seine Kennung.

const konto = (vertreter: Partial<Urlaubskonto>): Urlaubskonto => ({
  id: 'k-1',
  tenant_id: 't-1',
  user_id: 'u-anna',
  vertreter_id: null,
  jahr: 2026,
  jahresanspruch_tage: 30,
  uebertrag_tage: 0,
  eintrittsdatum: null,
  austrittsdatum: null,
  verfallen_am: '2027-03-31',
  verreichte_tage_snapshot: null,
  notiz: null,
  ...vertreter,
});

const aktive = [
  { id: 'u-anna', name: 'Anna Aktiv' },
  { id: 'u-nina', name: 'Nina Neu' },
];

describe('vertreterAnzeige', () => {
  it('liefert null ohne Vertreter', () => {
    expect(vertreterAnzeige(konto({}), new Map([['u-nina', 'Nina Neu']]))).toBeNull();
  });

  it('benennt den Vertreter aus der Antwort und nennt seinen Stand', () => {
    expect(vertreterAnzeige(konto({ vertreter_id: 'u-ben', vertreter_name: 'Ben Bande', vertreter_aktiv: false })))
      .toEqual({ id: 'u-ben', name: 'Ben Bande', ausgeschieden: true });
    expect(vertreterAnzeige(konto({ vertreter_id: 'u-nina', vertreter_name: 'Nina Neu', vertreter_aktiv: true })))
      .toEqual({ id: 'u-nina', name: 'Nina Neu', ausgeschieden: false });
  });

  it('lässt einen Vertreter ohne Stammsatz im Mandanten unbenannt und ohne Stand', () => {
    expect(vertreterAnzeige(konto({ vertreter_id: 'u-fremd', vertreter_name: null, vertreter_aktiv: null }))).toEqual({
      id: 'u-fremd',
      name: 'Person nicht im Mandant',
      ausgeschieden: false,
    });
  });

  it('greift nur ohne Namensfelder in der Antwort (älteres Backend) auf die Auswahl zurück', () => {
    const lookup = new Map([['u-ben', 'Ben Bande']]);
    expect(vertreterAnzeige(konto({ vertreter_id: 'u-ben' }), lookup)?.name).toBe('Ben Bande');
    // Antwort schlägt Auswahl: Der Stand der Auswahl sagt nichts über den Vertreter.
    expect(vertreterAnzeige(konto({ vertreter_id: 'u-ben', vertreter_name: 'Benjamin', vertreter_aktiv: false }), lookup))
      .toEqual({ id: 'u-ben', name: 'Benjamin', ausgeschieden: true });
  });
});

describe('vertreterLabel', () => {
  it('ergänzt „ausgeschieden“ nur beim Ausgeschiedenen', () => {
    expect(vertreterLabel({ id: 'u-ben', name: 'Ben Bande', ausgeschieden: true })).toBe(
      'Ben Bande (ausgeschieden)',
    );
    expect(vertreterLabel({ id: 'u-nina', name: 'Nina Neu', ausgeschieden: false })).toBe('Nina Neu');
  });
});

describe('vertreterOptionen', () => {
  it('stellt den eingetragenen Vertreter vor die Auswahl, wenn die Auswahl ihn nicht führt', () => {
    expect(
      vertreterOptionen(konto({ vertreter_id: 'u-ben', vertreter_name: 'Ben Bande', vertreter_aktiv: false }), aktive),
    ).toEqual([
      { id: 'u-ben', name: 'Ben Bande (ausgeschieden)' },
      { id: 'u-nina', name: 'Nina Neu' },
    ]);
  });

  it('führt einen Vertreter, der in der Auswahl steht, nicht doppelt', () => {
    expect(
      vertreterOptionen(konto({ vertreter_id: 'u-nina', vertreter_name: 'Nina Neu', vertreter_aktiv: true }), aktive),
    ).toEqual([{ id: 'u-nina', name: 'Nina Neu' }]);
  });

  it('bildet die Auswahl ohne den Kontoinhaber ab, wenn kein Vertreter eingetragen ist', () => {
    expect(vertreterOptionen(konto({}), aktive)).toEqual([{ id: 'u-nina', name: 'Nina Neu' }]);
  });

  it('hält auch einen Vertreter ohne Stammsatz im Mandanten als Option bereit', () => {
    expect(vertreterOptionen(konto({ vertreter_id: 'u-fremd', vertreter_name: null, vertreter_aktiv: null }), aktive))
      .toEqual([
        { id: 'u-fremd', name: 'Person nicht im Mandant' },
        { id: 'u-nina', name: 'Nina Neu' },
      ]);
  });

  it('benennt den Vertreter über die Auswahl, wenn die Antwort keinen Namen trägt', () => {
    expect(vertreterOptionen(konto({ vertreter_id: 'u-ben' }), aktive, new Map([['u-ben', 'Ben Bande']]))).toEqual([
      { id: 'u-ben', name: 'Ben Bande' },
      { id: 'u-nina', name: 'Nina Neu' },
    ]);
  });
});
