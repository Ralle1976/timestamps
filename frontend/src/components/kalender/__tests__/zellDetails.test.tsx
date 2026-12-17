import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { TeamMatrix } from '../TeamMatrix';
import { ZellDetails } from '../ZellDetails';
import type {
  MatrixLegendeEintrag,
  MatrixStatus,
  MatrixTag,
  MatrixZelle,
  TeamMatrix as TeamMatrixTyp,
} from '../../../types';

const LEGENDE = Object.fromEntries(
  (
    ['vollstaendig', 'offen', 'unvollstaendig', 'arbzg', 'fehlt', 'abwesend', 'frei', 'zukunft'] as MatrixStatus[]
  ).map((status) => [status, { label: `Label ${status}`, ton: 'grau', beschreibung: `Text ${status}` }]),
) as Record<MatrixStatus, MatrixLegendeEintrag>;

const TAG: MatrixTag = {
  datum: '2026-12-06',
  wochentag: 'So',
  ist_wochenende: true,
  ist_feiertag: true,
  feiertag: '1. Advent',
  ist_heute: false,
};

const SAUBER: MatrixZelle = {
  status: 'vollstaendig',
  netto_stunden: 8,
  pausen_minuten: 30,
  fehlbuchungen: [],
  hinweise: [],
  export_gesperrt: false,
  korrektur_offen: 0,
};

const BEFUND: MatrixZelle = {
  ...SAUBER,
  status: 'unvollstaendig',
  netto_stunden: 6.5,
  pausen_minuten: 15,
  fehlbuchungen: ['Gehen-Stempel fehlt', 'Pause kürzer als gesetzlich'],
  hinweise: ['Ruhezeit zum Folgetag nur 10,5 h'],
  export_gesperrt: true,
  export_sperre_grund: 'Offener Korrekturantrag vom 02.12.',
  korrektur_offen: 1,
};

const details = (zelle: MatrixZelle, legende = LEGENDE[zelle.status]) =>
  renderToStaticMarkup(
    <ZellDetails
      id="d1"
      name="Anna Beispiel"
      tag={TAG}
      zelle={zelle}
      legende={legende}
      onClose={() => undefined}
    />,
  );

const MATRIX: TeamMatrixTyp = {
  von_datum: '2026-12-01',
  bis_datum: '2026-12-03',
  tage: [
    { ...TAG, datum: '2026-12-01', wochentag: 'Di', ist_wochenende: false, ist_feiertag: false, feiertag: null },
    { ...TAG, datum: '2026-12-02', wochentag: 'Mi', ist_wochenende: false, ist_feiertag: false, feiertag: null },
    { ...TAG, datum: '2026-12-03', wochentag: 'Do', ist_wochenende: false, ist_feiertag: false, feiertag: null },
  ],
  mitarbeiter: [
    // Der 01.12. fehlt bei Anna bewusst: nicht bedienbarer Platzhalter.
    {
      id: 'u1',
      name: 'Anna Beispiel',
      kolonne_id: 'k1',
      kolonne_name: 'Bau',
      tage: { '2026-12-02': BEFUND, '2026-12-03': SAUBER },
    },
  ],
  legende: LEGENDE,
  generiert_am: '2026-12-17T00:00:00Z',
};

describe('ZellDetails (Touch-Ersatz für den Zell-Tooltip, #65)', () => {
  it('listet Status, Arbeitszeit, Fehlbuchungen, Hinweise und Sperrgrund im Klartext', () => {
    const html = details(BEFUND);

    expect(html).toContain('Anna Beispiel');
    expect(html).toContain('So, 06.12.2026');
    expect(html).toContain('Feiertag: 1. Advent');
    expect(html).toContain('Status: Label unvollstaendig');
    expect(html).toContain('– Text unvollstaendig');
    expect(html).toContain('Arbeitszeit 6,50 h (Pause 15 Min.)');
    expect(html).toContain('<li>Gehen-Stempel fehlt</li>');
    expect(html).toContain('<li>Pause kürzer als gesetzlich</li>');
    expect(html).toContain('<li>Ruhezeit zum Folgetag nur 10,5 h</li>');
    expect(html).toContain('Export gesperrt: Offener Korrekturantrag vom 02.12.');
    expect(html).not.toContain('Keine Fehlbuchungen');
    expect(html).toContain('id="d1"');
    expect(html).toContain('data-testid="team-matrix-zell-details"');
  });

  it('fällt beim Sperrgrund auf „offener Korrekturantrag“ zurück, wenn keiner geliefert wurde', () => {
    const html = details({ ...SAUBER, export_gesperrt: true, export_sperre_grund: null });

    expect(html).toContain('Export gesperrt: offener Korrekturantrag');
    expect(html).not.toContain('Keine Fehlbuchungen');
  });

  it('sagt bei einer Zelle ohne Befund ausdrücklich, dass nichts vorliegt', () => {
    const html = details(SAUBER);

    expect(html).toContain('Status: Label vollstaendig');
    expect(html).toContain('Keine Fehlbuchungen, keine Hinweise, Export nicht gesperrt.');
    expect(html).not.toContain('<li');
    expect(html).not.toContain('Export gesperrt:');
  });
});

describe('TeamMatrix: bedienbare Zellen', () => {
  it('rendert jede Zelle als Button mit Tooltip, Kontext-Label und aria-expanded=false', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <TeamMatrix matrix={MATRIX} />
      </MemoryRouter>,
    );

    expect(html).toContain('data-testid="team-matrix-zelle-u1-2026-12-02"');
    expect(html).toContain('data-testid="team-matrix-zelle-u1-2026-12-03"');
    expect(html).toContain('type="button"');
    expect(html).toContain('aria-expanded="false"');
    expect(html).not.toContain('aria-controls');
    expect(html).not.toContain('team-matrix-zell-details');
    // title bleibt die Begründungszeile wie bisher, ohne Befund der Status.
    expect(html).toContain(
      'title="Fehlbuchungen: Gehen-Stempel fehlt; Pause kürzer als gesetzlich | Hinweise: Ruhezeit zum Folgetag nur 10,5 h | Export gesperrt: Offener Korrekturantrag vom 02.12."',
    );
    expect(html).toContain('title="vollstaendig"');
    // Der Accessible Name nennt Status-Label und Stunden, nicht nur den Befund.
    expect(html).toContain(
      'aria-label="Anna Beispiel, Mi 02.12.2026 – Label unvollstaendig, 6,50 h – Fehlbuchungen: Gehen-Stempel fehlt; Pause kürzer als gesetzlich | Hinweise: Ruhezeit zum Folgetag nur 10,5 h | Export gesperrt: Offener Korrekturantrag vom 02.12."',
    );
    expect(html).toContain(
      'aria-label="Anna Beispiel, Do 03.12.2026 – Label vollstaendig, 8,00 h"',
    );
    // Tage ohne Zelle bleiben der nicht bedienbare Platzhalter.
    expect(html).not.toContain('data-testid="team-matrix-zelle-u1-2026-12-01"');
    expect(html).toMatch(/<td[^>]*>—<\/td>/);
  });
});
