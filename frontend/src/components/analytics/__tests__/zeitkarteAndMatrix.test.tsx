import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { FEHLZEIT_LEGENDE, fehlzeitGruppeVonTyp, fehlzeitStyleFuer } from '../../../utils/fehlzeiten';
import { ZeitkartePanel } from '../ZeitkartePanel';
import { AbwesenheitsMatrix } from '../../urlaub/AbwesenheitsMatrix';
import { ListenPagingLeiste } from '../../urlaub/ListenPagingLeiste';

describe('Fehlzeiten-Klassifikation (5 Hauptgruppen inkl. Lohn-Wertung)', () => {
  it('deckt alle 5 verbindlichen Fehlzeit-Typen mit Kuerzel und Lohn-Wertung ab', () => {
    expect(FEHLZEIT_LEGENDE.map((x) => x.kuerzel)).toEqual(['U', 'K', 'K0', 'ÜA', 'SF']);
    expect(fehlzeitGruppeVonTyp('urlaub')).toBe('urlaub');
    expect(fehlzeitGruppeVonTyp('krank')).toBe('krank_lfz');
    expect(fehlzeitGruppeVonTyp('krank_ohne_lfz')).toBe('krank_ohne_lfz');
    expect(fehlzeitGruppeVonTyp('fza')).toBe('ueberstundenabbau');
    expect(fehlzeitGruppeVonTyp('unbezahlt')).toBe('sonstige_fehlzeit');
    expect(fehlzeitStyleFuer('krank_ohne_lfz').lohnWertung).toContain('Krankengeld');
  });
});

describe('AbwesenheitsMatrix SSR-Rendering', () => {
  it('rendert Zeitraum-Umschalter (1W, 2W, 4W, Monat), Heute und alle 5 Legenden-Kuerzel', () => {
    const html = renderToStaticMarkup(<AbwesenheitsMatrix />);
    expect(html).toContain('1 Woche');
    expect(html).toContain('2 Wochen');
    expect(html).toContain('4 Wochen');
    expect(html).toContain('Monat');
    expect(html).toContain('Heute');
    expect(html).toContain('Krank ohne LFZ');
    expect(html).toContain('Überstundenabbau');
    expect(html).toContain('matrix-suche');
  });
});

describe('ListenPagingLeiste SSR-Rendering', () => {
  it('zeigt Bereich, Gesamtanzahl und Blaetter-Buttons bei grossen Listen', () => {
    const html = renderToStaticMarkup(
      <ListenPagingLeiste
        total={311}
        page={1}
        pageSize={20}
        onPageChange={() => {}}
        onPageSizeChange={() => {}}
        unitLabel="Konten"
      />
    );
    expect(html).toContain('Zeige 21–40 von 311 Konten');
    expect(html).toContain('Seite 2 / 16');
    expect(html).toContain('Vorherige Seite');
    expect(html).toContain('Nächste Seite');
  });
});

describe('ZeitkartePanel RBAC & Controls', () => {
  it('blendet Export-Buttons fuer Nicht-Admins strikt aus', () => {
    const html = renderToStaticMarkup(
      <ZeitkartePanel
        zeitraum="monat"
        onZeitraumChange={() => {}}
        stichtag="2026-12-11"
        onStichtagChange={() => {}}
        canExport={false}
        exporting={null}
        onExport={() => {}}
      />
    );
    expect(html).toContain('Wochenzeitkarte');
    expect(html).toContain('Monatszeitkarte');
    expect(html).not.toContain('zeitkarte-admin-exports');
    expect(html).not.toContain('DATEV');
  });

  it('zeigt Export-Buttons (CSV, PDF, DATEV) fuer Admins', () => {
    const html = renderToStaticMarkup(
      <ZeitkartePanel
        zeitraum="woche"
        onZeitraumChange={() => {}}
        stichtag="2026-12-11"
        onStichtagChange={() => {}}
        canExport={true}
        exporting={null}
        onExport={() => {}}
      />
    );
    expect(html).toContain('zeitkarte-admin-exports');
    expect(html).toContain('CSV');
    expect(html).toContain('PDF');
    expect(html).toContain('DATEV');
  });
});
