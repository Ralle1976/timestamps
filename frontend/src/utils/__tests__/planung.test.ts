import { describe, expect, it } from 'vitest';
import {
  NEUES_STAMMDATEN_FORM,
  RESSOURCE_TYP_LABEL,
  stammdatenAenderungen,
  stammdatenBody,
  stammdatenForm,
  type StammdatenForm,
} from '../planung';
import type { Ressource } from '../../types/planung';

function ressource(over: Partial<Ressource>): Ressource {
  return {
    id: 'r-1',
    typ: 'fahrzeug',
    name: 'Sprinter',
    mitarbeiter_id: null,
    kennzeichen: 'TS-BA 123',
    kategorie: 'Transportfahrzeug',
    kolonne_id: null,
    benoetigte_qualifikation: null,
    arbeitstage: null,
    tages_soll_stunden: null,
    ist_aktiv: true,
    qualifikationen: [],
    ...over,
  };
}

function form(over: Partial<StammdatenForm>): StammdatenForm {
  return {
    name: 'Sprinter',
    kennzeichen: 'TS-BA 123',
    kategorie: 'Transportfahrzeug',
    benoetigteQualifikationId: '',
    arbeitstage: [],
    tagesSollStunden: '',
    istAktiv: true,
    ...over,
  };
}

describe('planung: Ressourcentyp fahrzeug', () => {
  it('kennt das Label fuer alle Typen inklusive Fahrzeug', () => {
    expect(RESSOURCE_TYP_LABEL.fahrzeug).toBe('Fahrzeug');
    expect(Object.keys(RESSOURCE_TYP_LABEL).sort()).toEqual(['extern', 'fahrzeug', 'maschine', 'mitarbeiter']);
  });
});

describe('planung: stammdatenBody mit kategorie', () => {
  it('sendet Kennzeichen fuer fahrzeug und maschine, kategorie nur fuer fahrzeug', () => {
    expect(stammdatenBody('fahrzeug', form({}))).toMatchObject({
      name: 'Sprinter',
      kennzeichen: 'TS-BA 123',
      kategorie: 'Transportfahrzeug',
      benoetigte_qualifikation_id: undefined,
    });
    expect(stammdatenBody('maschine', form({ kennzeichen: 'BG-01', kategorie: 'soll weg' }))).toMatchObject({
      kennzeichen: 'BG-01',
      kategorie: undefined,
    });
    expect(stammdatenBody('mitarbeiter', form({}))).toMatchObject({
      kennzeichen: undefined,
      kategorie: undefined,
      name: undefined,
    });
  });

  it('leert Kennzeichen/Kategorie als null statt leerem String', () => {
    expect(stammdatenBody('fahrzeug', form({ kennzeichen: ' ', kategorie: '' }))).toMatchObject({
      kennzeichen: null,
      kategorie: null,
    });
  });
});

describe('planung: stammdatenAenderungen diffs kategorie', () => {
  it('erkennt geaenderte, geleerte und unveraenderte Kategorie', () => {
    const detail = ressource({});
    expect(stammdatenForm(detail).kategorie).toBe('Transportfahrzeug');

    expect(stammdatenAenderungen(detail, form({ kategorie: 'Kipper' }))).toEqual({
      kategorie: 'Kipper',
    });
    expect(stammdatenAenderungen(detail, form({ kategorie: '' }))).toEqual({
      kategorie: null,
    });
    expect(stammdatenAenderungen(detail, form({}))).toBeNull();

    const ohneKategorie = ressource({ typ: 'maschine', kategorie: null, kennzeichen: 'BG-01' });
    expect(stammdatenAenderungen(ohneKategorie, form({ kennzeichen: 'BG-01', kategorie: 'x' }))).toBeNull();
  });

  it('NEUES_STAMMDATEN_FORM enthaelt kategorie als leeren String', () => {
    expect(NEUES_STAMMDATEN_FORM.kategorie).toBe('');
  });
});
