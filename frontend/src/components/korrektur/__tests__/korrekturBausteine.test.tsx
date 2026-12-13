/**
 * Diff- und ArbZG-Darstellung: Die Sachbearbeiter-Entscheidung haengt an
 * diesen Texten, deshalb werden Alt/Neu und die Schweregrade geprueft.
 */
import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { ArbZGWirkungAnzeige, KorrekturDiff, KorrekturStatusChip } from '../KorrekturBausteine';
import type { ArbZGWirkung, KorrekturAntrag } from '../../../types';

const antrag: KorrekturAntrag = {
  id: '11111111-1111-1111-1111-111111111111',
  zeiteintrag_id: '22222222-2222-2222-2222-222222222222',
  user_id: '33333333-3333-3333-3333-333333333333',
  user_name: 'Max Mustermann',
  feld: 'timestamp',
  alt_wert: { wert: '2026-11-02T12:10:00+01:00' },
  neu_wert: { wert: '2026-11-02T12:06:00+01:00' },
  grund: 'Pause begann um 12:06',
  status: 'offen',
  rueckfrage: null,
  antwort: null,
  entscheidung_notiz: null,
  entschieden_von: null,
  entschieden_von_name: null,
  entschieden_am: null,
  created_at: '2026-11-02T13:00:00+01:00',
  updated_at: '2026-11-02T13:00:00+01:00',
  diff: [
    {
      feld: 'timestamp',
      label: 'Zeitpunkt',
      alt: '2026-11-02T12:10:00+01:00',
      neu: '2026-11-02T12:06:00+01:00',
    },
  ],
  arbzg: null,
  zeiteintrag: null,
  korrigierter_eintrag_id: null,
};

const wirkung: ArbZGWirkung = {
  schweregrad: 'verstoss',
  vorher_schweregrad: 'ok',
  tag: '2026-11-02',
  vorher: {
    netto_stunden: 6.5,
    pausen_minuten: 30,
    max_ueberschreitung: false,
    pausen_pflicht_minuten: 30,
    pausen_fehlbetrag_minuten: 0,
  },
  nachher: {
    netto_stunden: 7,
    pausen_minuten: 25,
    max_ueberschreitung: false,
    pausen_pflicht_minuten: 30,
    pausen_fehlbetrag_minuten: 5,
  },
  regeln: ['ArbZG_4_Pausenpflicht'],
  hinweise: ['Nachher: Pause 25 Min, vorgeschrieben sind 30 Min (ArbZG §4) — es fehlen 5 Min.'],
};

describe('KorrekturDiff', () => {
  it('zeigt Alt und Neu beschriftet an', () => {
    const html = renderToStaticMarkup(<KorrekturDiff antrag={antrag} />);
    expect(html).toContain('Zeitpunkt');
    expect(html).toContain('12:10');
    expect(html).toContain('12:06');
  });
});

describe('ArbZGWirkungAnzeige', () => {
  it('nennt den Schweregrad und den Fehlbetrag', () => {
    const html = renderToStaticMarkup(<ArbZGWirkungAnzeige wirkung={wirkung} />);
    expect(html).toContain('ArbZG-Verstoß');
    expect(html).toContain('Fehlt');
    expect(html).toContain('5 Min');
    expect(html).toContain('Pausenpflicht');
  });

  it('kennzeichnet einen unkritischen Zustand als solchen', () => {
    const ok: ArbZGWirkung = { ...wirkung, schweregrad: 'ok', regeln: [], hinweise: [] };
    const html = renderToStaticMarkup(<ArbZGWirkungAnzeige wirkung={ok} />);
    expect(html).toContain('Keine ArbZG-Auswirkung');
  });
});

describe('KorrekturStatusChip', () => {
  it('zeigt den Status als Text', () => {
    const html = renderToStaticMarkup(<KorrekturStatusChip status="rueckfrage" />);
    expect(html).toContain('Rückfrage');
  });
});
