import { describe, expect, it } from 'vitest';
import {
  auditPlanerBoard,
  auditSchichtplan,
  auditTeamMatrix,
  auditWunschbericht,
  extractCycleTokens,
} from '../logikAudit';
import { passeQuelleAnMitHinweis } from '../../components/analytics/wunschberichtUtils';
import type { BoardResponse } from '../../services/planungstafelService';
import type { WunschberichtKatalog, WunschberichtSpec } from '../../services/analyticsService';

function minimalBoard(): BoardResponse {
  return {
    von: '2026-12-14',
    bis: '2026-12-20',
    feiertage: {},
    zeilen: [
      {
        zeile_id: 'u1',
        ressource_typ: 'mitarbeiter',
        mitarbeiter_id: 'u1',
        kennzeichen: null,
        kategorie: null,
        name: 'Max',
        abteilung: null,
        kolonne_id: null,
        kolonne_name: null,
        qualifikation_id: null,
        qualifikation_name: null,
        einsaetze: [],
        abwesenheiten: [],
        konflikte: [],
      },
    ],
    ressourcen_zeilen: [],
    auftrags_dock: [],
    optionen: {
      abteilungen: ['Montage'],
      kolonnen: [{ id: 'k1', name: 'Kolonne A', mitglieder_zaehler: 3 }],
      auftraege: [{ id: 'a1', name: 'Neubau Schulhaus', nummer: 'A-100' }],
      maschinen: [{ id: 'm1', name: 'Bagger 3t' }],
      qualifikationen: [{ id: 'q1', name: 'Vorarbeiter' }],
    },
  };
}

describe('logikAudit', () => {
  it('erklaert bei Planer 2.0 0 Treffern die aktive Filterursache (inkl. auftrag_id) und bietet Reset', () => {
    const findings = auditPlanerBoard({
      board: minimalBoard(),
      filter: { auftrag_id: 'a1', maschine_id: 'm1', nur_konflikte: true },
      spurFilter: 'alle',
      sichtbareSpuren: [],
    });

    expect(findings).toHaveLength(1);
    expect(findings[0].id).toBe('planer-zero-matches');
    expect(findings[0].warum).toContain('A-100 · Neubau Schulhaus');
    expect(findings[0].warum).toContain('bereits auf Auftrag');
    expect(findings[0].warum).toContain('Bagger 3t');
    expect(findings[0].warum).toContain('Nur Konflikte');
    expect(findings[0].wizardSlug).toBe('planer-wochenplaner');
    expect(findings[0].actions?.some((a) => a.id === 'reset-filter')).toBe(true);
  });

  it('erkennt ausgeblendete Kolonnen-Mitglieder und bietet 1-Klick „Kolonne vollständig öffnen“', () => {
    const findings = auditPlanerBoard({
      board: minimalBoard(),
      filter: { status: 'bestaetigt' },
      spurFilter: 'alle',
      sichtbareSpuren: [
        { id: 'k:k1', typ: 'kolonne', name: 'Kolonne A', ausgeblendet: 2, mitglieder: [] },
      ],
    });

    expect(findings).toHaveLength(1);
    expect(findings[0].id).toBe('planer-kolonne-ausgeblendet');
    expect(findings[0].titel).toContain('2 Kolonnen-Mitglieder ausgeblendet');
    expect(findings[0].actions?.some((a) => a.id === 'open-kolonne:k1')).toBe(true);
  });

  it('diagnostiziert im Schichtplan fehlende kolonne_id, unbekannte Zyklus-Tokens, vor_start und Mitarbeiter ohne Kolonne', () => {
    expect(extractCycleTokens('2F-2S-2N-4FREI')).toEqual(['F', 'S', 'N', 'FREI']);

    const findings = auditSchichtplan({
      definitionen: [{ id: 'd1', code: 'F', name: 'Früh' }],
      zyklen: [
        {
          id: 'z1',
          name: 'Konti',
          muster: '2F-2W-2FREI',
          startdatum: '2026-12-20',
          zyklus_tokens: ['F', 'W', 'FREI'],
        },
      ],
      gruppen: [{ id: 'g1', name: 'A', zyklus_id: 'z1', kolonne_id: null }],
      plan: {
        von: '2026-12-01',
        bis: '2026-12-14',
        tage: [
          {
            datum: '2026-12-01',
            zellen: [{ datum: '2026-12-01', gruppe: 'A', code: null, quelle: 'vor_start' }],
          },
        ],
      },
      kolonnen: [{ id: 'k1', name: 'Kolonne Nord' }],
      mitarbeiterOhneKolonne: [{ id: 'u2', name: 'Sabine Frei' }],
    });

    const ids = findings.map((f) => f.id);
    expect(ids).toContain('schichtplan-gruppe-ohne-kolonne');
    expect(ids).toContain('schichtplan-zyklus-tokens-z1');
    expect(ids).toContain('schichtplan-vor-start');
    expect(ids).toContain('schichtplan-mitarbeiter-ohne-kolonne');
    expect(findings.find((f) => f.id === 'schichtplan-gruppe-ohne-kolonne')?.wizardSlug).toBe(
      'schichtplan-zyklus-einrichten',
    );
    expect(
      findings
        .find((f) => f.id === 'schichtplan-mitarbeiter-ohne-kolonne')
        ?.actions?.some((a) => a.to === '/teams'),
    ).toBe(true);
  });

  it('prueft Team-Matrix 0-Treffer-Filter und MAX_EINTRAEGE-Deckel', () => {
    const findings = auditTeamMatrix({
      gesamtMitarbeiter: 12,
      sichtbareMitarbeiter: 0,
      kolonneFilter: '__ohne__',
      abteilungFilter: 'Montage',
      mitarbeiterFilter: '',
      suchtext: 'Meier',
      mitarbeiterOhneKolonneAnzahl: 2,
      eintraegeAnzahl: 1000,
      maxEintraege: 1000,
    });

    expect(findings.map((f) => f.id)).toEqual([
      'kalender-max-eintraege',
      'kalender-team-matrix-zero',
    ]);
    expect(findings[1].warum).toContain('Ohne Kolonne');
    expect(findings[1].warum).toContain('Montage');
    expect(findings[1].warum).toContain('Meier');
  });

  it('meldet beim Wunschbericht weggefallene Spalten/Filter nach Quellenwechsel und 0-Treffer-Diagnose', () => {
    const katalog: WunschberichtKatalog = {
      spalten: [
        { key: 'mitarbeiter', label: 'Mitarbeiter', art: 'text', quellen: ['buchungen', 'stempelungen'], aggregate: false },
        { key: 'auftrag', label: 'Auftrag', art: 'text', quellen: ['buchungen'], aggregate: false },
        { key: 'typ', label: 'Stempeltyp', art: 'text', quellen: ['stempelungen'], aggregate: false },
      ],
      operatoren: [{ key: 'eq', label: 'ist gleich', werte: 1 }],
      operatoren_je_art: { text: ['eq'] },
      max_zeitraum_tage: 366,
      max_zeilen: 5000,
    };
    const spec: WunschberichtSpec = {
      quelle: 'stempelungen',
      spalten: ['mitarbeiter', 'auftrag'],
      gruppiere_nach: ['auftrag'],
      filter: [{ spalte: 'auftrag', operator: 'eq', wert: 'A1' }],
      von: '2026-12-01',
      bis: '2026-12-10',
    };
    const { spec: next, dropped } = passeQuelleAnMitHinweis(spec, katalog, 'buchungen');
    expect(next.spalten).toEqual(['mitarbeiter']);
    expect(next.gruppiere_nach).toEqual([]);
    expect(next.filter).toEqual([]);
    expect(dropped).toMatchObject({
      fromQuelle: 'Buchungen',
      toQuelle: 'Stempelungen',
      droppedColumns: ['Auftrag'],
      droppedGroupings: ['Auftrag'],
      droppedFilters: ['Auftrag'],
    });

    const findings = auditWunschbericht({
      dropNotice: dropped,
      ergebnisZeilenCount: 0,
      activeFilterCount: 2,
      quelleLabel: 'Stempelungen',
    });
    expect(findings.map((f) => f.id)).toEqual([
      'wunschbericht-quellenwechsel-drop',
      'wunschbericht-zero-matches',
    ]);
  });
});
