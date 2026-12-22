import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { AntragGenehmigungsSperre } from '../antrag/AntragGenehmigungsSperre';
import { AntragPruefKontextCard } from '../antrag/AntragPruefKontextCard';
import { gegenvorschlagMoeglich, hatKritischeWarnung, statusAnzeige } from '../antrag/antragPruefKontext';
import { MODULE_GUIDES } from '../../data/helpContent';
import type { AntragPruefKontext, AntragResponse } from '../../types';

// The report of #116: exit on 30.06.2026, leave for the first week of December.
const URLAUB: AntragResponse = {
  id: 'cccc3333-3333-3333-3333-333333333333',
  mitarbeiter_name: 'Nina Gegangen',
  // The account outlives the employment, so the person still gets as far as filing
  mitarbeiter_aktiv: true,
  mitarbeiter_austrittsdatum: '2026-06-30',
  typ: 'urlaub',
  von_datum: '2026-12-01',
  bis_datum: '2026-12-04',
  status: 'offen',
  created_at: '2026-11-20T09:00:00Z',
};

// Sentences of the backend (app/services/antrag_beschaeftigungsfenster.py)
const AUSGESCHIEDEN = 'Mitarbeiter zum 30.06.2026 ausgeschieden.';
const NACH_AUSTRITT =
  'Antragszeitraum (01.12.2026 – 04.12.2026) reicht über das Austrittsdatum (30.06.2026) hinaus.';
const VOR_EINTRITT =
  'Antragszeitraum (01.12.2026 – 04.12.2026) liegt vor dem Eintrittsdatum (07.12.2026).';
const ZEITRAUM = '<span class="whitespace-nowrap">01.12.2026 – 04.12.2026</span>';
const GESPERRT = `Dieser Antrag (${ZEITRAUM}) kann nicht genehmigt werden: bitte ablehnen`;

function kontext(felder: Partial<AntragPruefKontext> = {}): AntragPruefKontext {
  return {
    antrag_id: URLAUB.id,
    mitarbeiter_id: '22345678-1234-1234-1234-123456789014',
    mitarbeiter_name: 'Nina Gegangen',
    mitarbeiter_aktiv: true,
    eintrittsdatum: '2024-04-01',
    austrittsdatum: '2026-06-30',
    ausgeschieden: true,
    beschaeftigungsstatus: 'ausgeschieden',
    antrag_nach_austritt: true,
    urlaubskonto_vorhanden: true,
    jahr: 2026,
    jahresanspruch_tage: 30.0,
    verbraucht_tage: 30.0,
    resturlaub_tage: 0.0,
    beantragte_arbeitstage: 4.0,
    geschaetzte_stunden: 32.0,
    resturlaub_nach_genehmigung: -4.0,
    resturlaub_ueberschritten: false,
    beschaeftigungs_sperre_grund: AUSGESCHIEDEN,
    kollisionen: [],
    warnungen: [AUSGESCHIEDEN, NACH_AUSTRITT],
    ...felder,
  };
}

function sperre(pruef: AntragPruefKontext, antrag: AntragResponse | null = URLAUB): string {
  return renderToStaticMarkup(<AntragGenehmigungsSperre kontext={pruef} antrag={antrag} />);
}

describe('Issue #116: kein Antrag ohne Beschäftigung', () => {
  it('ist eine kritische Warnung, sobald das Backend die Genehmigung sperrt – auch ohne Austritt', () => {
    const vorEintritt = kontext({
      ausgeschieden: false,
      antrag_nach_austritt: false,
      austrittsdatum: null,
      beschaeftigungsstatus: 'aktiv',
      beschaeftigungs_sperre_grund: VOR_EINTRITT,
      warnungen: [],
    });

    expect(hatKritischeWarnung(vorEintritt)).toBe(true);
    expect(hatKritischeWarnung({ ...vorEintritt, beschaeftigungs_sperre_grund: null })).toBe(false);
  });

  it('nennt den Grund des Backends und lässt für einen Ausgeschiedenen nur das Ablehnen', () => {
    const html = sperre(kontext());

    // The alert itself carries the id that aria-describedby of the approve button names
    expect(html).toMatch(/^<div(?=[^>]*\srole="alert")(?=[^>]*\sid="approval-gesperrt-hinweis")/);
    expect(html).toContain('Genehmigung nicht möglich');
    expect(html).toContain(`${AUSGESCHIEDEN} ${GESPERRT}.`);
    expect(html).not.toContain('Gegenvorschlag');
  });

  it('benennt den Gegenvorschlag als Ausweg, solange die Beschäftigung noch Tage hat', () => {
    const html = sperre(
      kontext({
        ausgeschieden: false,
        beschaeftigungsstatus: 'austritt_geplant',
        beschaeftigungs_sperre_grund: NACH_AUSTRITT,
      }),
    );

    expect(html).toContain(
      `${NACH_AUSTRITT} ${GESPERRT} oder Tage innerhalb der Beschäftigung als Gegenvorschlag anbieten.`,
    );
  });

  it('verzichtet auf den Zeitraum, wenn die Liste den Antrag nicht mehr kennt', () => {
    expect(sperre(kontext(), null)).toContain(`${AUSGESCHIEDEN} Dieser Antrag kann nicht`);
  });

  it('lässt einen Gegenvorschlag nur zu, solange die Beschäftigung nicht beendet ist', () => {
    expect(gegenvorschlagMoeglich(null)).toBe(true);
    expect(gegenvorschlagMoeglich(kontext({ beschaeftigungsstatus: 'aktiv' }))).toBe(true);
    expect(gegenvorschlagMoeglich(kontext({ beschaeftigungsstatus: 'austritt_geplant' }))).toBe(true);
    expect(gegenvorschlagMoeglich(kontext())).toBe(false);
    expect(gegenvorschlagMoeglich(kontext({ beschaeftigungsstatus: 'inaktiv' }))).toBe(false);
  });

  it('sagt bei gebuchten Tagen weiterhin den Satz aus #217', () => {
    const html = sperre(
      kontext({
        ausgeschieden: false,
        antrag_nach_austritt: false,
        austrittsdatum: null,
        beschaeftigungsstatus: 'aktiv',
        genehmigung_geblockt: true,
        beschaeftigungs_sperre_grund: null,
      }),
    );

    expect(html).toContain(
      `Dieser Antrag (${ZEITRAUM}) überschneidet sich mit einer bereits gebuchten Abwesenheit dieses Mitarbeiters. Er kann nicht genehmigt werden: bitte ablehnen oder freie Tage als Gegenvorschlag anbieten.`,
    );
  });

  it('zeigt den Beschäftigungsstatus auf der Karte und führt ihre Warnungen als Alarm', () => {
    const pruef = kontext();
    const html = renderToStaticMarkup(
      <AntragPruefKontextCard
        kontext={pruef}
        selectedRequest={URLAUB}
        statusInfo={statusAnzeige(pruef, URLAUB)}
        loadingKontext={false}
        kontextError={null}
      />,
    );

    expect(html).toContain('data-testid="approval-employee-status-badge"');
    expect(html).toContain('Ausgeschieden zum 30.06.2026');
    expect(html).toContain('zr-schichtkante-blockiert');
    expect(html).toContain('<div role="alert" data-testid="approval-context-warnings"');
  });

  it('dokumentiert die Sperre in helpContent.ts', () => {
    const entry = MODULE_GUIDES.find((g) => g.route === '/antraege');
    const joined = `${entry?.description} ${(entry?.steps ?? []).join(' ')}`;

    expect(joined).toContain('ohne Beschäftigung');
    expect(joined).toContain('Krankmeldungen');
  });
});
