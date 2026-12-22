import { describe, expect, it } from 'vitest';
import type { CockpitKpi } from '../../../types';
import { LEGAL_COMPASS_ENTRIES } from '../../../data/legalCompassContent';
import { inboxListe } from '../vrBoardAuswahl';
import { infoSeite } from '../vrInfoTextur';
import { tagLabel } from '../vrKalender';
import { VR_STATIONS } from '../vrPanels';
import { zielFuerTreffer, zielLabel, type VrZiel } from '../vrTreffer';
import {
  AKTIONS_ZONEN, INBOX, INBOX_EINTRAEGE, WAND, aktionsLabel, type Uv,
} from '../vrWallLayout';
import { MIT, apiKey, board, controller, konflikt, kpi } from './vrFixtures';

/** Mitte des n-ten Felds eines Streifens (UV, unten = 0). */
const feldMitte = (index: number, anzahl: number): Uv => ({ x: (index + 0.5) / anzahl, y: 0.5 });
/** Mitte eines Zonen-Rechtecks, das in Canvas-Koordinaten liegt (oben = 0). */
const zonenMitte = ({ x, y, w, h }: { x: number; y: number; w: number; h: number }): Uv => ({ x: x + w / 2, y: 1 - (y + h / 2) });

describe('zielFuerTreffer', () => {
  it('Wand: der UV-Punkt löst die gezeichnete Zelle auf; Kopf und Fuß treffen nichts', async () => {
    const { c } = controller();
    await c.boardLaden();
    const zeilenHoehe = (WAND.fussVon - WAND.kopfBis) / 6;
    const uv = { x: WAND.name + (1.5 / 7) * (1 - WAND.name), y: 1 - (WAND.kopfBis + 3.5 / 4 * zeilenHoehe) };

    expect(zielFuerTreffer('wand', uv, null, c.stand)).toEqual({
      art: 'zelle', zelle: { zeileId: MIT, datum: '2026-12-08', slot: 'nacht' },
    });
    expect(zielFuerTreffer('wand', { x: 0.5, y: 1 - 0.1 }, null, c.stand)).toBeNull();
    expect(zielFuerTreffer('wand', { x: 0.5, y: 0.01 }, null, c.stand)).toBeNull();
  });

  it('Wand ohne Board oder unterhalb der letzten Zeile liefert keine Zelle', async () => {
    const { c } = controller();
    const zeilenHoehe = (WAND.fussVon - WAND.kopfBis) / 6;
    const zeile = (r: number): Uv => ({ x: 0.5, y: 1 - (WAND.kopfBis + (r + 0.1) * zeilenHoehe) });

    expect(zielFuerTreffer('wand', zeile(0), null, c.stand)).toBeNull();

    await c.boardLaden();
    expect(zielFuerTreffer('wand', zeile(3), null, c.stand)).not.toBeNull();
    expect(zielFuerTreffer('wand', zeile(4), null, c.stand)).toBeNull();
  });

  it('Inbox: Einträge in der Reihenfolge der Liste, unter dem letzten Eintrag nichts', async () => {
    const antwort = board();
    antwort.zeilen[0].konflikte.push(konflikt());
    antwort.ressourcen_zeilen[1].konflikte.push(
      konflikt({ typ: 'maschinenkonflikt', mitarbeiter_id: null, datum: '2026-12-07', slot: 'tag', hart: false }),
    );
    const { c } = controller(antwort);
    await c.boardLaden();
    const reihenHoehe = (INBOX.fussVon - INBOX.kopfBis) / INBOX_EINTRAEGE;
    const eintrag = (i: number): Uv => ({ x: 0.5, y: 1 - (INBOX.kopfBis + (i + 0.5) * reihenHoehe) });

    expect(zielFuerTreffer('inbox', eintrag(0), null, c.stand)).toEqual({ art: 'inbox', index: 0 });
    expect(zielFuerTreffer('inbox', eintrag(1), null, c.stand)).toEqual({ art: 'inbox', index: 1 });
    expect(zielFuerTreffer('inbox', eintrag(2), null, c.stand)).toBeNull();
  });

  it('Nav-Streifen, Werkzeug-Streifen und Aktionspanel lösen jedes Feld auf sich selbst', () => {
    const stand = controller().c.stand;

    expect(zielFuerTreffer('nav', feldMitte(0, 8), null, stand)).toEqual({ art: 'nav', aktion: { kind: 'panel', id: 'planer' } });
    expect(zielFuerTreffer('nav', feldMitte(6, 8), null, stand)).toEqual({ art: 'nav', aktion: { kind: 'open-2d' } });
    expect(zielFuerTreffer('nav', feldMitte(7, 8), null, stand)).toEqual({ art: 'nav', aktion: { kind: 'leave-vr' } });
    expect(zielFuerTreffer('werkzeug', feldMitte(2, 5), null, stand)).toEqual({ art: 'werkzeug', aktion: 'nur-konflikte' });
    expect(zielFuerTreffer('werkzeug', feldMitte(4, 5), null, stand)).toEqual({ art: 'werkzeug', aktion: 'zeilen-vor' });
    for (const zone of AKTIONS_ZONEN) {
      expect(zielFuerTreffer('aktion', zonenMitte(zone), null, stand)).toEqual({ art: 'aktion', zone: zone.id });
    }
    expect(zielFuerTreffer('aktion', { x: 0.5, y: 1 - 0.1 }, null, stand)).toBeNull();
  });

  it('ohne Fläche trifft nur eine Station; Info- und Lage-Fläche sind keine Ziele', () => {
    const stand = controller().c.stand;

    expect(zielFuerTreffer(null, { x: 0.5, y: 0.5 }, 'crew', stand)).toEqual({ art: 'station', station: 'crew' });
    expect(zielFuerTreffer(null, { x: 0.5, y: 0.5 }, null, stand)).toBeNull();
    expect(zielFuerTreffer('info', { x: 0.5, y: 0.5 }, null, stand)).toBeNull();
    expect(zielFuerTreffer('lage', { x: 0.5, y: 0.5 }, null, stand)).toBeNull();
  });
});

describe('zielLabel', () => {
  it('nennt Station, Zelle, Inbox-Eintrag, Nav-Aktion, Werkzeug und Aktionszone', async () => {
    const { c } = controller();
    await c.boardLaden();
    const label = (ziel: VrZiel) => zielLabel(ziel, c.stand);

    expect(tagLabel('2026-12-08')).toBe('Di 08.12.');
    expect(label({ art: 'station', station: 'crew' })).toBe(`Station: ${VR_STATIONS.find((s) => s.key === 'crew')?.label}`);
    expect(label({ art: 'zelle', zelle: { zeileId: MIT, datum: '2026-12-08', slot: 'nacht' } })).toBe('Zelle: Anna Schmitt · Di 08.12. · Nacht');
    expect(label({ art: 'inbox', index: 0 })).toBe('Konflikt-Inbox: Eintrag in der Wand öffnen');
    expect(label({ art: 'nav', aktion: { kind: 'panel', id: 'audit' } })).toBe('Panel wechseln');
    expect(label({ art: 'nav', aktion: { kind: 'open-2d' } })).toBe('In 2D öffnen');
    expect(label({ art: 'nav', aktion: { kind: 'leave-vr' } })).toBe('VR verlassen');
    expect(label({ art: 'werkzeug', aktion: 'nur-konflikte' })).toBe('Filter: nur Konflikte');
    expect(label({ art: 'aktion', zone: 'speichern' })).toBe(aktionsLabel('speichern'));
  });
});

describe('inboxListe', () => {
  it('sortiert harte Konflikte vor Hinweisen, dann nach Datum und Schicht', () => {
    const antwort = board();
    antwort.zeilen[1].konflikte.push(konflikt({ typ: 'ruhezeit', datum: '2026-12-07', slot: 'tag', hart: false }));
    antwort.zeilen[0].konflikte.push(
      konflikt({ datum: '2026-12-09', slot: 'frueh' }),
      konflikt({ datum: '2026-12-08', slot: 'spaet' }),
      konflikt({ typ: 'maschinenkonflikt', datum: '2026-12-08', slot: 'frueh' }),
    );

    expect(inboxListe(antwort).map(({ zeile, konflikt: k }) => `${zeile.zeile_id} ${k.datum} ${k.slot}`)).toEqual([
      'mit-1 2026-12-08 frueh', 'mit-1 2026-12-08 spaet', 'mit-1 2026-12-09 frueh', 'mit-2 2026-12-07 tag',
    ]);
    expect(inboxListe(null)).toEqual([]);
  });
});

describe('infoSeite', () => {
  it('Auswertung: ohne KPI Striche, mit KPI die Live-Werte; ein Ladefehler steht in der Fußzeile', () => {
    const { c } = controller();
    expect(infoSeite('auswertung', c.stand).karten.every((k) => k.wert === '–')).toBe(true);

    c.setKpi(kpi());
    const seite = infoSeite('auswertung', c.stand);
    expect(seite.karten.map((k) => [k.label, k.wert])).toEqual([
      ['Monatsabschluss', '38 / 42'], ['DATEV-Export', 'offen'], ['Überstunden', '12.5 h'],
      ['Resturlaub', '18.5 Tage'], ['Offene Urlaubsanträge', '3.0 Tage'], ['Offene Schichten heute', '2'],
    ]);
    expect(seite.karten[0].zusatz).toBe('Stufe 3: Freigegeben');
    expect(seite.karten[1].zusatz).toBe('Letzter Lauf 01.12.2026 06:00');
    expect(seite.karten[5].ton).toBe('warnung');

    c.setKpi(kpi(), 'KPI nicht erreichbar');
    expect(infoSeite('auswertung', c.stand).fuss).toBe('KPI nicht erreichbar');
  });

  it('Audit: Integrität unter 100 % ist Gefahr, nicht berechenbare Kennzahlen stehen als Zeilen', () => {
    const { c } = controller();
    c.setKpi(kpi({ export: { gesperrt: true, letzter_lauf: null } }));
    const seite = infoSeite('auswertung', c.stand);
    expect(seite.karten[1]).toMatchObject({ wert: 'gesperrt', zusatz: 'Noch kein Lauf', ton: 'gefahr' });

    c.setKpi(kpi());
    expect(infoSeite('audit', c.stand).karten[0]).toMatchObject({ wert: '100.0 %', ton: 'ok' });

    c.setKpi(kpi({ audit: { integritaet_prozent: 99.5, eintraege: 1204 }, fehler: ['audit'] }));
    const audit = infoSeite('audit', c.stand);
    expect(audit.karten[0]).toMatchObject({ wert: '99.5 %', ton: 'gefahr' });
    expect(audit.zeilen).toEqual([{ zellen: ['audit'], ton: 'gefahr' }]);
    expect(audit.spalten).toHaveLength(1);
  });

  it('eine Teil-Antwort des KPI-Endpunkts reißt die Panels nicht: überall Striche', () => {
    const { c } = controller();
    c.setKpi({} as CockpitKpi);

    for (const panel of ['auswertung', 'audit'] as const) {
      const seite = infoSeite(panel, c.stand);
      expect(seite.karten.every((k) => ['–', 'offen', 'nicht gesperrt'].includes(k.wert))).toBe(true);
      expect(seite.karten.every((k) => k.zusatz === undefined || !k.zusatz.includes('undefined'))).toBe(true);
    }
  });

  it('Integrationen: nur Präfix und Metadaten, nie der Schlüssel; Rest verweist auf die 2D-Ansicht', () => {
    const { c } = controller();
    c.setApiKeys([
      apiKey(),
      apiKey({ id: 'key-2', name: 'Cron', prefix: 'zk_91c2', scope: 'admin', is_active: false, gueltig_bis: '2027-03-31T12:00:00+02:00' }),
    ]);
    const seite = infoSeite('integrationen', c.stand);
    expect(seite.karten.map((k) => k.wert)).toEqual(['2', '1', '1']);
    expect(seite.zeilen[0].zellen).toEqual(['Buchhaltung', 'Lesen', 'zk_7f3a…', 'noch nie', 'unbegrenzt', 'aktiv']);
    expect(seite.zeilen[1].zellen.slice(1)).toEqual(['Admin', 'zk_91c2…', 'noch nie', '31.03.2027', 'deaktiviert']);

    c.setApiKeys(Array.from({ length: 12 }, (_, i) => apiKey({ id: `key-${i}`, name: `Schlüssel ${i}` })));
    expect(infoSeite('integrationen', c.stand).fuss).toBe('2 weitere in der 2D-Ansicht.');

    c.setApiKeys([], 'Endpoint nicht erreichbar');
    expect(infoSeite('integrationen', c.stand).fuss).toBe('Endpoint nicht erreichbar');
  });

  it('Hilfe: Bedienung, Rechtsfragen und der Hinweis, dass die Session beim Panel-Wechsel bleibt', () => {
    const seite = infoSeite('hilfe', controller().c.stand);
    expect(seite.karten.map((k) => k.label)).toEqual(['Desktop', 'Controller', 'Touch']);
    expect(seite.zeilen).toHaveLength(LEGAL_COMPASS_ENTRIES.length);
    expect(seite.fuss).toContain('ohne die VR-Session zu beenden');
  });
});
