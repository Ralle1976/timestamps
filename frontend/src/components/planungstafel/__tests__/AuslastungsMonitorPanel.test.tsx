import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { AuslastungsMonitorPanel } from '../AuslastungsMonitorPanel';
import type { BoardResponse } from '../../../services/planungstafelService';

const MOCK_BOARD: BoardResponse = {
  von: '2026-12-14',
  bis: '2026-12-18',
  feiertage: {},
  optionen: {
    abteilungen: ['Tiefbau'],
    kolonnen: [{ id: 'k-1', name: 'Kolonne Nord' }],
    auftraege: [{ id: 'a-1', name: 'Rathausplatz Sanierung', nummer: 'AUF-101', status: 'aktiv' }],
    maschinen: [
      { id: 'm-1', name: 'Sprinter Kastenwagen', nummer: 'B-TS 101' },
      { id: 'm-2', name: 'Minibagger Kubota 3t', nummer: 'BAG-3T' },
    ],
    qualifikationen: [],
  },
  zeilen: [
    {
      zeile_id: 'u-1',
      ressource_typ: 'mitarbeiter',
      mitarbeiter_id: 'u-1',
      kennzeichen: null,
      kategorie: null,
      name: 'Lukas Becker',
      abteilung: 'Tiefbau',
      kolonne_id: 'k-1',
      kolonne_name: 'Kolonne Nord',
      qualifikation_id: null,
      qualifikation_name: 'Vorarbeiter',
      soll_stunden: 40,
      plan_stunden: 44,
      abwesenheiten: [],
      konflikte: [],
      einsaetze: [
        {
          id: 'e-1',
          datum: '2026-12-14',
          slot: 'tag',
          start_zeit: '07:00',
          end_zeit: '17:00',
          status: 'bestaetigt',
          notiz: null,
          mitarbeiter_id: 'u-1',
          ressource_id: null,
          ressource_name: null,
          auftrag_id: 'a-1',
          kolonne_id: 'k-1',
          maschine_id: 'm-1',
          auftrag_name: 'Rathausplatz Sanierung',
          maschine_name: 'Sprinter Kastenwagen',
        },
      ],
    },
  ],
  ressourcen_zeilen: [],
};

describe('AuslastungsMonitorPanel (Wave 8A)', () => {
  it('berechnet Personal- und Maschinen-/Fahrzeug-Auslastung samt Feinjustierungs-Regler', () => {
    const html = renderToStaticMarkup(
      <AuslastungsMonitorPanel board={MOCK_BOARD} startDatum="2026-12-14" zoom="woche" />
    );
    expect(html).toContain('data-testid="auslastungsmonitor-panel"');
    expect(html).toContain('data-testid="auslastung-soll-slider"');
    expect(html).toContain('Lukas Becker');
    expect(html).toContain('Sprinter Kastenwagen');
    expect(html).toContain('Minibagger Kubota 3t');
    expect(html).toContain('Freie Kapazität');
  });
});
