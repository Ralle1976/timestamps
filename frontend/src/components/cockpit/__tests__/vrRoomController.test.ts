import { describe, expect, it, vi } from 'vitest';
import { wandZeilen } from '../vrBoardAuswahl';
import { kalenderwoche, montagDerWoche, plusTage } from '../vrKalender';
import type { BoardResponse } from '../../../services/planungstafelService';
import {
  AUF_NORD, AUF_SUED, FAHRZEUG, KOL_A, MASCHINE_1, MASCHINE_2, MIT, MIT_B,
  board, controller, einsatz,
} from './vrFixtures';

describe('VrRoomController', () => {
  it('startet in der Woche des heutigen Montags und lädt das Board mit von/bis', async () => {
    const { c, dienste } = controller();
    expect(c.stand.von).toBe('2026-12-07');
    expect(c.stand.bis).toBe('2026-12-13');
    expect(c.stand.activeVrPanel).toBe('planer');
    await c.boardLaden();
    expect(dienste.getBoard).toHaveBeenCalledWith('2026-12-07', '2026-12-13', {});
    expect(c.stand.board?.zeilen[0].name).toBe('Anna Schmitt');
  });

  it('Panel-Wechsel und jeder Planungs-Klick beenden die XR-Session nie', async () => {
    const { c } = controller();
    const end = vi.fn(async () => undefined);
    c.sessionSetzen({ end });
    await c.boardLaden();

    for (const id of ['inbox', 'auswertung', 'audit', 'integrationen', 'hilfe', 'planer'] as const) {
      c.panelOeffnen(id);
    }
    await c.woche(1);
    await c.woche(-1);
    await c.nurKonflikteUmschalten();
    c.zeilenSeite(1);
    for (const key of ['worker', 'crew', 'vehicle', 'machine', 'site'] as const) c.stationWaehlen(key);
    c.fokusAufheben();

    c.zelleWaehlen({ zeileId: MIT, datum: '2026-12-08', slot: 'nacht' });
    c.optionSchritt('auftrag', 1);
    await c.einsatzAnlegen();
    c.zelleWaehlen({ zeileId: MIT, datum: '2026-12-07', slot: 'frueh' });
    c.einsatzUmlegenStarten();
    c.zelleWaehlen({ zeileId: MIT_B, datum: '2026-12-10', slot: 'spaet' });
    await c.einsatzStornieren();
    await c.einsatzStornieren();

    expect(end).not.toHaveBeenCalled();
  });

  it('nur „VR verlassen" und „In 2D öffnen" beenden die Session', async () => {
    const { c } = controller();
    const end = vi.fn(async () => undefined);
    c.sessionSetzen({ end });

    await c.vrVerlassen();
    expect(end).toHaveBeenCalledTimes(1);

    c.panelOeffnen('inbox');
    const route = await c.in2dOeffnen();
    expect(end).toHaveBeenCalledTimes(2);
    expect(route).toBe('/inbox');
  });

  it('Einsatz anlegen: createEinsatz mit der Haupt-Ressource, danach sofort getBoard neu', async () => {
    const { c, dienste } = controller();
    await c.boardLaden();
    vi.mocked(dienste.getBoard).mockClear();

    c.zelleWaehlen({ zeileId: MIT, datum: '2026-12-08', slot: 'tag' });
    c.optionSchritt('auftrag', 1);
    c.slotWaehlen('nacht');
    await c.einsatzAnlegen();

    expect(dienste.createEinsatz).toHaveBeenCalledWith({
      mitarbeiter_id: MIT, ressource_id: null, datum: '2026-12-08', slot: 'nacht', status: 'geplant',
      auftrag_id: AUF_SUED, kolonne_id: KOL_A, maschine_id: null,
      start_zeit: null, end_zeit: null, notiz: null,
    });
    expect(dienste.getBoard).toHaveBeenCalledTimes(1);
    expect(vi.mocked(dienste.getBoard).mock.invocationCallOrder[0]).toBeGreaterThan(
      vi.mocked(dienste.createEinsatz).mock.invocationCallOrder[0],
    );
    expect(c.stand.meldung).toEqual({ typ: 'ok', text: 'Einsatz angelegt.' });
    expect(c.stand.auswahl?.einsatzId).toBe('e-neu');
  });

  it('Ressourcen-Zeile: ressource_id statt mitarbeiter_id, Kolonne ohne', async () => {
    const { c, dienste } = controller();
    await c.boardLaden();
    c.zelleWaehlen({ zeileId: FAHRZEUG, datum: '2026-12-09', slot: 'frueh' });
    await c.einsatzAnlegen();
    expect(dienste.createEinsatz).toHaveBeenCalledWith(
      expect.objectContaining({ mitarbeiter_id: null, ressource_id: FAHRZEUG, kolonne_id: null }),
    );
  });

  it('Einsatz ändern: updateEinsatz mit dem neuen Auftrag, danach getBoard neu', async () => {
    const { c, dienste } = controller();
    await c.boardLaden();
    c.zelleWaehlen({ zeileId: MIT, datum: '2026-12-07', slot: 'frueh' });
    expect(c.stand.auswahl?.einsatzId).toBe('e-alt');
    c.optionSchritt('maschine', 1);
    await c.einsatzAnlegen();

    expect(dienste.createEinsatz).not.toHaveBeenCalled();
    expect(dienste.updateEinsatz).toHaveBeenCalledWith('e-alt', expect.objectContaining({
      maschine_id: MASCHINE_2, auftrag_id: AUF_NORD, status: 'geplant', slot: 'frueh',
    }));
    expect(dienste.getBoard).toHaveBeenCalledTimes(2);
  });

  it('Einsatz umlegen: updateEinsatz auf die Zielzelle, Zeiten und Notiz bleiben', async () => {
    const { c, dienste } = controller(board([einsatz({ start_zeit: '07:00', notiz: 'Tor 3' })]));
    await c.boardLaden();
    c.zelleWaehlen({ zeileId: MIT, datum: '2026-12-07', slot: 'frueh' });
    c.einsatzUmlegenStarten();
    expect(c.stand.umlegen).toBe('e-alt');
    expect(c.stand.auswahl).toBeNull();
    c.zelleWaehlen({ zeileId: MIT_B, datum: '2026-12-10', slot: 'spaet' });
    await vi.waitFor(() => expect(c.stand.busy).toBe(false));

    expect(dienste.updateEinsatz).toHaveBeenCalledWith('e-alt', expect.objectContaining({
      mitarbeiter_id: MIT_B, ressource_id: null, datum: '2026-12-10', slot: 'spaet',
      auftrag_id: AUF_NORD, maschine_id: MASCHINE_1, start_zeit: '07:00', notiz: 'Tor 3',
    }));
    expect(c.stand.umlegen).toBeNull();
    expect(dienste.getBoard).toHaveBeenCalledTimes(2);
  });

  it('Storno nur nach Bestätigung, danach getBoard neu und Auswahl zu', async () => {
    const { c, dienste } = controller();
    await c.boardLaden();
    c.zelleWaehlen({ zeileId: MIT, datum: '2026-12-07', slot: 'frueh' });

    await c.einsatzStornieren();
    expect(dienste.stornoEinsatz).not.toHaveBeenCalled();
    expect(c.stand.stornoBestaetigt).toBe(true);

    await c.einsatzStornieren();
    expect(dienste.stornoEinsatz).toHaveBeenCalledWith('e-alt');
    expect(dienste.getBoard).toHaveBeenCalledTimes(2);
    expect(c.stand.auswahl).toBeNull();
  });

  it('Fehler einer Mutation wird gemeldet und lässt Auswahl und Session bestehen', async () => {
    const { c, dienste } = controller();
    const end = vi.fn(async () => undefined);
    c.sessionSetzen({ end });
    await c.boardLaden();
    vi.mocked(dienste.createEinsatz).mockRejectedValueOnce(new Error('Doppelbelegung'));
    c.zelleWaehlen({ zeileId: MIT, datum: '2026-12-08', slot: 'tag' });

    await c.einsatzAnlegen();
    expect(c.stand.meldung).toEqual({ typ: 'fehler', text: 'Doppelbelegung' });
    expect(c.stand.auswahl?.zeileId).toBe(MIT);
    expect(c.stand.busy).toBe(false);
    expect(end).not.toHaveBeenCalled();
  });

  it('Station wählen filtert die Wand-Zeilen und durchläuft die Einträge', async () => {
    const { c } = controller();
    await c.boardLaden();
    const namen = () => wandZeilen(c.stand.fokus, c.stand.board).map((z) => z.name);

    expect(namen()).toEqual(['Anna Schmitt', 'Ben Weber', 'Sprinter Kastenwagen', 'Bagger 1']);

    c.stationWaehlen('crew');
    expect(namen()).toEqual(['Anna Schmitt', 'Ben Weber']);
    c.stationWaehlen('crew');
    expect(namen()).toEqual(['Anna Schmitt']);
    expect(c.stand.fokus).toEqual({ station: 'crew', index: 0 });

    c.stationWaehlen('vehicle');
    expect(namen()).toEqual(['Sprinter Kastenwagen']);
    c.stationWaehlen('machine');
    expect(namen()).toEqual(['Bagger 1']);
    c.stationWaehlen('worker');
    expect(namen()).toEqual(['Anna Schmitt', 'Ben Weber']);
    c.stationWaehlen('worker');
    expect(namen()).toEqual(['Anna Schmitt']);
    c.stationWaehlen('site');
    expect(namen()).toEqual(['Anna Schmitt', 'Bagger 1']);

    c.fokusAufheben();
    expect(namen()).toHaveLength(4);
  });

  it('Woche und Filter landen in getBoard; die Zeilenseite springt zurück', async () => {
    const { c, dienste } = controller();
    await c.boardLaden();
    c.zeilenSeite(1);
    expect(c.stand.zeilenSeite).toBe(0);

    await c.woche(1);
    expect(c.stand.von).toBe('2026-12-14');
    expect(c.stand.bis).toBe('2026-12-20');
    expect(dienste.getBoard).toHaveBeenLastCalledWith('2026-12-14', '2026-12-20', {});

    await c.nurKonflikteUmschalten();
    expect(dienste.getBoard).toHaveBeenLastCalledWith('2026-12-14', '2026-12-20', { nur_konflikte: true });
    expect(c.stand.nurKonflikte).toBe(true);
  });

  it('Woche und Konfliktfilter bleiben gesperrt, solange eine Mutation läuft', async () => {
    const { c, dienste } = controller();
    await c.boardLaden();
    let freigeben: () => void = () => undefined;
    vi.mocked(dienste.createEinsatz).mockImplementationOnce(
      () => new Promise((loesen) => { freigeben = () => loesen(einsatz({ id: 'e-neu' })); }),
    );
    c.zelleWaehlen({ zeileId: MIT, datum: '2026-12-08', slot: 'tag' });
    const anlegen = c.einsatzAnlegen();
    expect(c.stand.busy).toBe(true);

    await c.woche(1);
    await c.nurKonflikteUmschalten();
    expect(c.stand.von).toBe('2026-12-07');
    expect(c.stand.nurKonflikte).toBe(false);

    // Nach der Mutation zeigt die Auswahl weiter die Zelle der gezeigten Woche.
    freigeben();
    await anlegen;
    expect(c.stand.auswahl).toEqual({ zeileId: MIT, datum: '2026-12-08', slot: 'tag', einsatzId: 'e-neu' });
    expect(dienste.getBoard).toHaveBeenCalledTimes(2);

    await c.woche(1);
    expect(c.stand.von).toBe('2026-12-14');
  });

  it('eine veraltete Board-Antwort überschreibt nicht die neuere Woche', async () => {
    const { c, dienste } = controller();
    let ersteLos: (b: BoardResponse) => void = () => undefined;
    vi.mocked(dienste.getBoard)
      .mockImplementationOnce(() => new Promise((loes) => { ersteLos = loes; }))
      .mockResolvedValueOnce({ ...board(), von: '2026-12-14', bis: '2026-12-20' });

    const erster = c.boardLaden();
    const zweiter = c.woche(1);
    ersteLos(board());
    await Promise.all([erster, zweiter]);
    expect(c.stand.board?.von).toBe('2026-12-14');
  });

  it('Datumshelfer rechnen kalendorisch über Monats- und Jahresgrenzen', () => {
    expect(montagDerWoche('2026-12-09')).toBe('2026-12-07');
    expect(montagDerWoche('2027-01-01')).toBe('2026-12-28');
    expect(plusTage('2026-12-28', 6)).toBe('2027-01-03');
    expect(kalenderwoche('2026-12-07')).toBe(50);
    expect(kalenderwoche('2027-01-01')).toBe(53);
  });
});
