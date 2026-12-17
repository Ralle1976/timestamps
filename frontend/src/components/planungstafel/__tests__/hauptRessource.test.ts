import { describe, expect, it } from 'vitest';
import {
  hauptRessourceId,
  hauptRessourcePayload,
  hauptRessourcePayloadAusTyp,
  zeilenFuerTyp,
  zeileUntertitel,
} from '../hauptRessource';
import { vorschauKonflikte } from '../konfliktPreview';
import type { BoardResponse, ZeileOut } from '../../../services/planungstafelService';

function zeile(over: Partial<ZeileOut> & Pick<ZeileOut, 'zeile_id' | 'ressource_typ' | 'name'>): ZeileOut {
  return {
    mitarbeiter_id: null,
    kennzeichen: null,
    kategorie: null,
    abteilung: null,
    kolonne_id: null,
    kolonne_name: null,
    qualifikation_id: null,
    qualifikation_name: null,
    abwesenheiten: [],
    einsaetze: [],
    konflikte: [],
    ...over,
  };
}

const MITARBEITER = zeile({
  zeile_id: 'ma-1', ressource_typ: 'mitarbeiter', mitarbeiter_id: 'ma-1', name: 'Anna Schmitt',
  kolonne_name: 'Kolonne A',
});
const FAHRZEUG = zeile({
  zeile_id: 'fz-1', ressource_typ: 'fahrzeug', name: 'Sprinter',
  kennzeichen: 'TS-BA 123', kategorie: 'Transportfahrzeug',
});
const MASCHINE = zeile({ zeile_id: 'ms-1', ressource_typ: 'maschine', name: 'Bagger 1', kennzeichen: 'BG-01' });

const BOARD: BoardResponse = {
  von: '2026-12-07',
  bis: '2026-12-13',
  optionen: { abteilungen: [], kolonnen: [], auftraege: [], maschinen: [], qualifikationen: [] },
  zeilen: [MITARBEITER],
  ressourcen_zeilen: [FAHRZEUG, MASCHINE],
};

describe('hauptRessource: Zeilenauswahl je Typ', () => {
  it('liefert Mitarbeiter aus zeilen, Fahrzeuge/Maschinen gefiltert aus ressourcen_zeilen', () => {
    expect(zeilenFuerTyp(BOARD, 'mitarbeiter')).toEqual([MITARBEITER]);
    expect(zeilenFuerTyp(BOARD, 'fahrzeug')).toEqual([FAHRZEUG]);
    expect(zeilenFuerTyp(BOARD, 'maschine')).toEqual([MASCHINE]);
  });
});

describe('hauptRessource: Payload-Mapping der Haupt-Ressource', () => {
  it('Mitarbeiter-Zeilen senden mitarbeiter_id, Ressourcen-Zeilen ressource_id', () => {
    expect(hauptRessourcePayload(MITARBEITER)).toEqual({ mitarbeiter_id: 'ma-1', ressource_id: null });
    expect(hauptRessourcePayload(FAHRZEUG)).toEqual({ mitarbeiter_id: null, ressource_id: 'fz-1' });
    expect(hauptRessourcePayload(MASCHINE)).toEqual({ mitarbeiter_id: null, ressource_id: 'ms-1' });
    expect(hauptRessourcePayloadAusTyp('mitarbeiter', 'ma-1')).toEqual({ mitarbeiter_id: 'ma-1', ressource_id: null });
    expect(hauptRessourcePayloadAusTyp('fahrzeug', 'fz-1')).toEqual({ mitarbeiter_id: null, ressource_id: 'fz-1' });
    expect(hauptRessourceId(FAHRZEUG)).toBe('fz-1');
    expect(hauptRessourceId(MITARBEITER)).toBe('ma-1');
  });

  it('baut den Zeilen-Untertitel je Typ (Kennzeichen · Kategorie bzw. Maschine)', () => {
    expect(zeileUntertitel(FAHRZEUG)).toBe('TS-BA 123 · Transportfahrzeug');
    expect(zeileUntertitel(MASCHINE)).toBe('Maschine · BG-01');
    expect(zeileUntertitel(MITARBEITER)).toBe('Kolonne A');
  });
});

describe('konfliktPreview: Mitarbeiter-Regeln feuern nicht fuer Ressourcen-Zeilen', () => {
  it('Fahrzeug-Zeile kennt nur Doppelbelegung — keine Abwesenheit/Ruhezeit/Maschinenschein', () => {
    const mitEinsatz = zeile({
      zeile_id: 'ma-9', ressource_typ: 'mitarbeiter', mitarbeiter_id: 'ma-9', name: 'Nacht',
      abwesenheiten: [{ von_datum: '2026-12-08', bis_datum: '2026-12-08', typ: 'urlaub', typ_label: 'Urlaub' }],
    });
    const maKonflikte = vorschauKonflikte(mitEinsatz, [mitEinsatz], '2026-12-08', '2026-12-08', 'tag', 'm-1');
    expect(maKonflikte.map((k) => k.regel)).toContain('Abwesenheit');
    expect(maKonflikte.map((k) => k.regel)).toContain('Maschinenschein');

    const fzDoppelt = zeile({
      zeile_id: 'fz-9', ressource_typ: 'fahrzeug', name: 'Kipper',
      abwesenheiten: [{ von_datum: '2026-12-08', bis_datum: '2026-12-08', typ: 'urlaub', typ_label: 'Urlaub' }],
      einsaetze: [{
        id: 'e-1', datum: '2026-12-08', slot: 'tag', start_zeit: null, end_zeit: null,
        status: 'geplant', notiz: null, mitarbeiter_id: null, ressource_id: 'fz-9', ressource_name: 'Kipper',
        auftrag_id: null, kolonne_id: null, maschine_id: null, auftrag_name: null, maschine_name: null,
      }],
    });
    const fzKonflikte = vorschauKonflikte(fzDoppelt, [fzDoppelt], '2026-12-08', '2026-12-08', 'tag', 'm-1');
    const regeln = fzKonflikte.map((k) => k.regel);
    expect(regeln).toContain('Doppelbelegung');
    expect(regeln).not.toContain('Abwesenheit');
    expect(regeln).not.toContain('Ruhezeit');
    expect(regeln).not.toContain('Maschinenschein');
    expect(regeln).not.toContain('Maschinenkonflikt');
  });
});
