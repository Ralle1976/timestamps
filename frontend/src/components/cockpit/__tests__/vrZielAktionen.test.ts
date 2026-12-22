import { describe, expect, it, vi } from 'vitest';
import { portalFuerPanel } from '../vrPanels';
import { zielAusfuehren } from '../vrZielAktionen';
import { MIT, board, controller, konflikt } from './vrFixtures';

describe('zielAusfuehren', () => {
  it('Station, Zelle, Inbox-Eintrag, Werkzeug und Panel-Wechsel enden die Session nie', async () => {
    const { c, dienste } = controller(board([], [konflikt()]));
    await c.boardLaden();
    const end = vi.fn(async () => undefined);
    c.sessionSetzen({ end });
    const route = vi.fn();
    const umgebung = { route, xrAktiv: true };

    await zielAusfuehren(c, { art: 'station', station: 'worker' }, umgebung);
    expect(c.stand.fokus).toEqual({ station: 'worker', index: -1 });

    await zielAusfuehren(c, { art: 'zelle', zelle: { zeileId: MIT, datum: '2026-12-08', slot: 'tag' } }, umgebung);
    expect(c.stand.auswahl).toMatchObject({ zeileId: MIT, datum: '2026-12-08', slot: 'tag', einsatzId: null });

    await zielAusfuehren(c, { art: 'nav', aktion: { kind: 'panel', id: 'inbox' } }, umgebung);
    expect(c.stand.activeVrPanel).toBe('inbox');

    await zielAusfuehren(c, { art: 'inbox', index: 0 }, umgebung);
    expect(c.stand.activeVrPanel).toBe('planer');
    expect(c.stand.auswahl).toMatchObject({ zeileId: MIT, slot: 'spaet' });

    const von = c.stand.von;
    await zielAusfuehren(c, { art: 'werkzeug', aktion: 'woche-vor' }, umgebung);
    expect(c.stand.von).not.toBe(von);
    expect(dienste.getBoard).toHaveBeenCalledTimes(2);

    await zielAusfuehren(c, { art: 'werkzeug', aktion: 'nur-konflikte' }, umgebung);
    expect(c.stand.nurKonflikte).toBe(true);
    expect(dienste.getBoard).toHaveBeenCalledTimes(3);

    const seite = vi.spyOn(c, 'zeilenSeite');
    await zielAusfuehren(c, { art: 'werkzeug', aktion: 'zeilen-vor' }, umgebung);
    await zielAusfuehren(c, { art: 'werkzeug', aktion: 'zeilen-zurueck' }, umgebung);
    expect(seite.mock.calls).toEqual([[1], [-1]]);

    await zielAusfuehren(c, { art: 'aktion', zone: 'schliessen' }, umgebung);
    expect(c.stand.auswahl).toBeNull();

    expect(end).not.toHaveBeenCalled();
    expect(route).not.toHaveBeenCalled();
  });

  it('nur „VR verlassen“ und „In 2D öffnen“ enden die Session; ohne Brille führen beide in die 2D-App', async () => {
    const { c } = controller();
    await c.boardLaden();
    const end = vi.fn(async () => undefined);
    c.sessionSetzen({ end });
    const route = vi.fn();

    await zielAusfuehren(c, { art: 'nav', aktion: { kind: 'leave-vr' } }, { route, xrAktiv: true });
    expect(end).toHaveBeenCalledTimes(1);
    expect(route).not.toHaveBeenCalled();

    await zielAusfuehren(c, { art: 'nav', aktion: { kind: 'open-2d' } }, { route, xrAktiv: true });
    expect(end).toHaveBeenCalledTimes(2);
    expect(route).toHaveBeenCalledWith(portalFuerPanel('planer').route);

    await zielAusfuehren(c, { art: 'nav', aktion: { kind: 'leave-vr' } }, { route, xrAktiv: false });
    expect(route).toHaveBeenLastCalledWith('/cockpit');
    expect(end).toHaveBeenCalledTimes(2);
  });
});
