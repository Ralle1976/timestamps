import { describe, expect, it, vi } from 'vitest';
import {
  AUF_NORD, AUF_SUED, KOL_B, MASCHINE_2, MASCHINE_ZEILE, MIT,
  board, controller, konflikt, zeile,
} from './vrFixtures';

function boardMitKonfliktKonstruktor() {
  const antwort = board();
  antwort.ressourcen_zeilen[1].konflikte.push(konflikt({ mitarbeiter_id: null, datum: '2026-12-10', slot: 'nacht' }));
  return antwort;
}

describe('VrRoomController: Konflikt-Inbox', () => {
  it('Eintrag der Inbox öffnet die Planungstafel und wählt die Konfliktzelle', async () => {
    const { c } = controller(boardMitKonfliktKonstruktor());
    const end = vi.fn(() => Promise.resolve());
    c.sessionSetzen({ end });
    await c.boardLaden();
    c.panelOeffnen('inbox');

    c.inboxEintragWaehlen(0);

    expect(c.stand.activeVrPanel).toBe('planer');
    expect(c.stand.auswahl).toEqual({ zeileId: MASCHINE_ZEILE, datum: '2026-12-10', slot: 'nacht', einsatzId: null });
    expect(c.stand.fokus).toBeNull();
    expect(c.stand.zeilenSeite).toBe(0);
    expect(end).not.toHaveBeenCalled();
  });

  it('ein Konflikt weiter unten öffnet die Zeilenseite, auf der er liegt', async () => {
    const antwort = board();
    antwort.zeilen.push(
      ...Array.from({ length: 8 }, (_, i) => zeile({ zeile_id: `m-${i}`, mitarbeiter_id: `m-${i}`, name: `M ${i}` })),
    );
    antwort.zeilen[7].konflikte.push(konflikt({ slot: 'frueh' }));
    const { c } = controller(antwort);
    await c.boardLaden();

    c.inboxEintragWaehlen(0);

    expect(c.stand.zeilenSeite).toBe(1);
    expect(c.stand.auswahl).toEqual({ zeileId: 'm-5', datum: '2026-12-08', slot: 'frueh', einsatzId: null });
  });

  it('während eines Umlegens und bei unbekanntem Eintrag passiert nichts', async () => {
    const { c } = controller(boardMitKonfliktKonstruktor());
    await c.boardLaden();
    c.zelleWaehlen({ zeileId: MIT, datum: '2026-12-07', slot: 'frueh' });
    c.einsatzUmlegenStarten();

    c.inboxEintragWaehlen(0);
    expect(c.stand.umlegen).toBe('e-alt');

    c.auswahlSchliessen();
    c.inboxEintragWaehlen(5);
    expect(c.stand.activeVrPanel).toBe('planer');
    expect(c.stand.auswahl).toBeNull();
  });
});

describe('VrRoomController: Aktionspanel', () => {
  it('feldWaehlen setzt Auftrag, Kolonne, Maschine und Schicht direkt; null heißt „ohne“', async () => {
    const { c } = controller();
    await c.boardLaden();
    c.zelleWaehlen({ zeileId: MIT, datum: '2026-12-08', slot: 'tag' });

    c.feldWaehlen('auftrag', AUF_SUED);
    c.feldWaehlen('kolonne', KOL_B);
    c.feldWaehlen('maschine', MASCHINE_2);
    c.feldWaehlen('slot', 'nacht');
    expect(c.stand.formular).toEqual({ auftrag_id: AUF_SUED, kolonne_id: KOL_B, maschine_id: MASCHINE_2, slot: 'nacht' });

    c.feldWaehlen('auftrag', null);
    c.feldWaehlen('slot', null);
    expect(c.stand.formular).toEqual({ auftrag_id: null, kolonne_id: KOL_B, maschine_id: MASCHINE_2, slot: 'tag' });
  });

  it('aktionsZone bedient Feld, Speichern, Schließen, Umlegen und Storno wie die Laser-Zonen', async () => {
    const { c, dienste } = controller();
    await c.boardLaden();
    c.zelleWaehlen({ zeileId: MIT, datum: '2026-12-08', slot: 'tag' });
    expect(c.stand.formular.auftrag_id).toBe(AUF_NORD);
    await c.aktionsZone('auftrag-weiter');
    expect(c.stand.formular.auftrag_id).toBe(AUF_SUED);
    await c.aktionsZone('auftrag-zurueck');
    await c.aktionsZone('auftrag-zurueck');
    expect(c.stand.formular.auftrag_id).toBeNull();

    await c.aktionsZone('auftrag-weiter');
    await c.aktionsZone('speichern');
    expect(dienste.createEinsatz).toHaveBeenCalledTimes(1);
    expect(dienste.createEinsatz).toHaveBeenCalledWith(expect.objectContaining({ auftrag_id: AUF_NORD, datum: '2026-12-08', slot: 'tag' }));

    await c.aktionsZone('schliessen');
    expect(c.stand.auswahl).toBeNull();

    c.zelleWaehlen({ zeileId: MIT, datum: '2026-12-07', slot: 'frueh' });
    c.aktionsZone('umlegen');
    expect(c.stand.umlegen).toBe('e-alt');
    expect(c.stand.auswahl).toBeNull();

    c.auswahlSchliessen();
    c.zelleWaehlen({ zeileId: MIT, datum: '2026-12-07', slot: 'frueh' });
    await c.aktionsZone('stornieren');
    expect(dienste.stornoEinsatz).not.toHaveBeenCalled();
    expect(c.stand.stornoBestaetigt).toBe(true);

    await c.aktionsZone('stornieren');
    expect(dienste.stornoEinsatz).toHaveBeenCalledWith('e-alt');
    expect(c.stand.auswahl).toBeNull();
  });

  it('belegte Schicht: Meldung statt Mutation, Auswahl und Session bleiben', async () => {
    const { c, dienste } = controller();
    const end = vi.fn(() => Promise.resolve());
    c.sessionSetzen({ end });
    await c.boardLaden();
    c.zelleWaehlen({ zeileId: MIT, datum: '2026-12-07', slot: 'tag' });
    c.feldWaehlen('slot', 'frueh');

    await c.einsatzAnlegen();

    expect(dienste.createEinsatz).not.toHaveBeenCalled();
    expect(c.stand.meldung?.typ).toBe('fehler');
    expect(c.stand.auswahl?.zeileId).toBe(MIT);
    expect(c.stand.busy).toBe(false);
    expect(end).not.toHaveBeenCalled();
  });

  it('Zeilen blättern innerhalb der Seiten und nicht darüber hinaus', async () => {
    const antwort = board();
    antwort.zeilen.push(...Array.from({ length: 4 }, (_, i) => zeile({ zeile_id: `m-${i}`, name: `M ${i}` })));
    const { c } = controller(antwort);
    await c.boardLaden();

    c.zeilenSeite(-1);
    expect(c.stand.zeilenSeite).toBe(0);
    c.zeilenSeite(1);
    expect(c.stand.zeilenSeite).toBe(1);
    c.zeilenSeite(1);
    expect(c.stand.zeilenSeite).toBe(1);
  });
});
