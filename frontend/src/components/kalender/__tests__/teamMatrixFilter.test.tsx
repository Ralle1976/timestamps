import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import {
  LEERER_MATRIX_FILTER,
  collectMatrixFilterOptions,
  filterTeamMatrix,
  type MitarbeiterMetaInfo,
} from '../scope';
import { TeamMatrix } from '../TeamMatrix';
import type { MatrixLegendeEintrag, MatrixStatus, TeamMatrix as TeamMatrixTyp } from '../../../types';

const LEER_LEGENDE = Object.fromEntries(
  (
    ['vollstaendig', 'offen', 'unvollstaendig', 'arbzg', 'fehlt', 'abwesend', 'frei', 'zukunft'] as MatrixStatus[]
  ).map((status) => [status, { label: status, ton: 'grau', beschreibung: status }]),
) as Record<MatrixStatus, MatrixLegendeEintrag>;

const SAMPLE_MATRIX: TeamMatrixTyp = {
  von_datum: '2026-12-01',
  bis_datum: '2026-12-02',
  tage: [
    { datum: '2026-12-01', wochentag: 'Di', ist_wochenende: false, ist_heute: false, ist_feiertag: false },
    { datum: '2026-12-02', wochentag: 'Mi', ist_wochenende: false, ist_heute: false, ist_feiertag: false },
  ],
  mitarbeiter: [
    { id: 'u1', name: 'Anna Bau', kolonne_id: 'k1', kolonne_name: 'Bau', tage: {} },
    { id: 'u2', name: 'Bernd Solo', kolonne_id: null, kolonne_name: null, tage: {} },
    { id: 'u3', name: 'Carla Tiefbau', kolonne_id: 'k2', kolonne_name: 'Tiefbau', tage: {} },
  ],
  legende: LEER_LEGENDE,
  generiert_am: '2026-12-17T00:00:00Z',
};

const META = new Map<string, MitarbeiterMetaInfo>([
  ['u1', { id: 'u1', name: 'Anna Bau', kolonne_id: 'k1', abteilung: 'Hochbau' }],
  ['u2', { id: 'u2', name: 'Bernd Solo', kolonne_id: null, abteilung: 'Logistik' }],
  ['u3', { id: 'u3', name: 'Carla Tiefbau', kolonne_id: 'k2', abteilung: 'Tiefbau' }],
]);

describe('TeamMatrix Filter & Canvas Integration', () => {
  it('filtert nach Ohne Kolonne, Abteilung, einzelnem Mitarbeiter und Suchtext', () => {
    const opts = collectMatrixFilterOptions(SAMPLE_MATRIX, META);
    expect(opts.ohneKolonneCount).toBe(1);
    expect(opts.abteilungen).toEqual(['Hochbau', 'Logistik', 'Tiefbau']);
    expect(opts.kolonnen.map((k) => k.id)).toEqual(['k1', 'k2']);

    expect(
      filterTeamMatrix(
        SAMPLE_MATRIX,
        { ...LEERER_MATRIX_FILTER, kolonneFilter: '__ohne__' },
        META,
      ).mitarbeiter.map((m) => m.id),
    ).toEqual(['u2']);

    expect(
      filterTeamMatrix(
        SAMPLE_MATRIX,
        { ...LEERER_MATRIX_FILTER, abteilungFilter: 'Tiefbau' },
        META,
      ).mitarbeiter.map((m) => m.id),
    ).toEqual(['u3']);

    expect(
      filterTeamMatrix(
        SAMPLE_MATRIX,
        { ...LEERER_MATRIX_FILTER, mitarbeiterId: 'u1' },
        META,
      ).mitarbeiter.map((m) => m.id),
    ).toEqual(['u1']);

    expect(
      filterTeamMatrix(
        SAMPLE_MATRIX,
        { ...LEERER_MATRIX_FILTER, suchtext: 'solo' },
        META,
      ).mitarbeiter.map((m) => m.id),
    ).toEqual(['u2']);
  });

  it('rendert TeamMatrix im ResizableMaximizeCanvas und behaelt topControls auch bei 0 Treffern', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <TeamMatrix
          matrix={{ ...SAMPLE_MATRIX, mitarbeiter: [] }}
          topControls={<div data-testid="team-matrix-filter-bar">Filterleiste</div>}
          emptyText="0 Treffer im Filter"
        />
      </MemoryRouter>,
    );

    expect(html).toContain('data-testid="canvas-kalender-team-matrix"');
    expect(html).toContain('data-testid="team-matrix-filter-bar"');
    expect(html).toContain('0 Treffer im Filter');
  });
});
