/**
 * Analytics-Komponenten als statisches Markup (react-dom/server).
 * Kein jsdom/RTL noetig — geprueft werden Inhalt, ARIA und Layout-Klassen,
 * die fuer Mobile/Touch relevant sind.
 */
import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { AnalyticsToolbar } from '../AnalyticsToolbar';
import { BalkenDiagramm } from '../BalkenDiagramm';
import { ComplianceBadge } from '../ComplianceBadge';
import { ExportButtons } from '../ExportButtons';
import { KpiKarte } from '../KpiKarte';
import { MitarbeiterTabelle } from '../MitarbeiterTabelle';
import { ZeitraumUmschalter } from '../ZeitraumUmschalter';
import { ShieldCheck } from 'lucide-react';
import type { AnalyticsMitarbeiter, AnalyticsSerienPunkt } from '../../../types/analytics';

function person(overrides: Partial<AnalyticsMitarbeiter> = {}): AnalyticsMitarbeiter {
  return {
    user_id: '11111111-1111-1111-1111-111111111111',
    name: 'Max Mustermann',
    personalnummer: '0042',
    kolonne_id: null,
    soll_stunden: 160,
    ist_stunden: 156,
    saldo_stunden: -4,
    kumulativ_saldo_stunden: 6,
    urlaub_stunden: 8,
    krank_stunden: 0,
    nacht_stunden: 2.5,
    sonntag_stunden: 1,
    feiertag_stunden: 0,
    pausen_verstoesse: 1,
    tages_verstoesse: 0,
    ruhezeit_verstoesse: 0,
    tage: 20,
    compliance_status: 'rot',
    warnungen: ['ArbZG §4: Testhinweis'],
    jarbschg_verstoesse: 0,
    mutterschutz_aktiv: false,
    schutz_warnungen: ['JArbSchG: Testhinweis'],
    ...overrides,
  };
}

const serie: AnalyticsSerienPunkt[] = [
  {
    label: 'KW 47', von: '2026-11-16', bis: '2026-11-22',
    soll_stunden: 40, ist_stunden: 42, saldo_stunden: 2,
  },
  {
    label: 'KW 48', von: '2026-11-23', bis: '2026-11-29',
    soll_stunden: 40, ist_stunden: 38, saldo_stunden: -2,
  },
];

describe('KpiKarte', () => {
  it('zeigt Titel, Wert und Hinweis', () => {
    const html = renderToStaticMarkup(
      <KpiKarte title="Ist-Stunden" value="156,00 Std" hint="Urlaub 8,00 Std" icon={ShieldCheck} />
    );
    expect(html).toContain('Ist-Stunden');
    expect(html).toContain('156,00 Std');
    expect(html).toContain('Urlaub 8,00 Std');
  });
});

describe('ComplianceBadge', () => {
  it('zeigt das Statuslabel und die Ampel-Farbe', () => {
    const html = renderToStaticMarkup(<ComplianceBadge status="rot" />);
    expect(html).toContain('ArbZG-Verstoß');
    expect(html).toContain('bg-red-100');
    expect(html).toContain('Compliance: ');
    expect(html).not.toContain('aria-label="Compliance: ArbZG-Verstoß"');
  });

  it('compact blendet nur den Text aus, nicht das Label', () => {
    const html = renderToStaticMarkup(<ComplianceBadge status="gruen" compact />);
    expect(html).toContain('aria-label="Compliance: ArbZG konform"');
    expect(html).not.toContain('>ArbZG konform<');
  });
});

describe('AnalyticsToolbar', () => {
  it('verbindet Zeitraumwahl, Stichtag und Exporte', () => {
    const html = renderToStaticMarkup(
      <AnalyticsToolbar
        zeitraum="monat"
        onZeitraumChange={() => undefined}
        stichtag="2026-11-26"
        onStichtagChange={() => undefined}
        onExport={() => undefined}
        exporting={null}
        canExport={true}
        disabled={false}
        zeitraumInfo={{
          typ: 'monat',
          label: '11/2026',
          von: '2026-11-01',
          bis: '2026-11-30',
        }}
        mitarbeiter={3}
      />
    );

    expect(html).toContain('Zeitraum');
    expect(html).toContain('Stichtag');
    expect(html).toContain('value="2026-11-26"');
    expect(html).toContain('CSV');
    expect(html).toContain('DATEV');
    expect(html).toContain('11/2026');
    expect(html).toContain('3 Mitarbeiter');
  });

  it('blendet CSV/PDF/DATEV fuer Nicht-Admins standardmaessig aus (DSGVO)', () => {
    const html = renderToStaticMarkup(
      <AnalyticsToolbar
        zeitraum="monat"
        onZeitraumChange={() => undefined}
        stichtag="2026-11-26"
        onStichtagChange={() => undefined}
        onExport={() => undefined}
        exporting={null}
        disabled={false}
      />
    );
    expect(html).not.toContain('CSV');
    expect(html).not.toContain('PDF');
    expect(html).not.toContain('DATEV');
  });
});

describe('ZeitraumUmschalter', () => {
  it('bietet Woche/Monat mit 44px-Zielen und aria-pressed', () => {
    const html = renderToStaticMarkup(
      <ZeitraumUmschalter wert="monat" onChange={() => undefined} />
    );
    expect(html).toContain('Woche');
    expect(html).toContain('Monat');
    expect(html.match(/min-h-\[44px\]/g)).toHaveLength(2);
    expect(html).toContain('aria-pressed="true"');
    expect(html).toContain('aria-pressed="false"');
  });
});

describe('ExportButtons', () => {
  it('bietet CSV, PDF und DATEV als touch-taugliche Buttons', () => {
    const html = renderToStaticMarkup(
      <ExportButtons onExport={() => undefined} aktiv={null} />
    );
    expect(html).toContain('>CSV<');
    expect(html).toContain('>PDF<');
    expect(html).toContain('>DATEV<');
    expect(html.match(/min-h-\[44px\]/g)).toHaveLength(3);
  });

  it('sperrt die anderen Exporte waehrend eines laufenden Downloads', () => {
    const html = renderToStaticMarkup(
      <ExportButtons onExport={() => undefined} aktiv="pdf" />
    );
    // CSV + DATEV wegen aktiv, PDF wegen isLoading
    expect(html.match(/disabled=""/g)).toHaveLength(3);
  });
});

describe('BalkenDiagramm', () => {
  it('rendert ein zugaengliches SVG mit Balken und Legende', () => {
    const html = renderToStaticMarkup(<BalkenDiagramm serie={serie} />);
    expect(html).toContain('role="img"');
    expect(html).toContain('<title>');
    expect(html).toContain('Soll');
    expect(html).toContain('Ist');
    expect(html.match(/<rect /g)).toHaveLength(4);
    expect(html).toContain('KW 47');
    expect(html).toContain('KW 48');
  });

  it('zeigt einen leeren Zustand ohne Serie', () => {
    const html = renderToStaticMarkup(<BalkenDiagramm serie={[]} />);
    expect(html).toContain('Keine Verlaufsdaten');
  });
});

describe('MitarbeiterTabelle', () => {
  it('rendert Desktop-Tabelle und mobile Karten', () => {
    const html = renderToStaticMarkup(<MitarbeiterTabelle kennzahlen={[person()]} />);
    expect(html).toContain('Max Mustermann');
    expect(html).toContain('PN 0042');
    expect(html).toContain('-4,00 Std');
    expect(html).toContain('ArbZG-Verstoß');
    expect(html).toContain('hidden overflow-x-auto md:block');
    expect(html).toContain('md:hidden');
    expect(html).toContain('Hinweise (1)');
    expect(html).toContain('Testhinweis');
    expect(html).toContain('Schutz: JArbSchG/MuSchG');
  });

  it('zeigt den leeren Zustand', () => {
    const html = renderToStaticMarkup(<MitarbeiterTabelle kennzahlen={[]} />);
    expect(html).toContain('Keine Mitarbeiter im Auswertungsbereich');
  });
});
