import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import type { ComponentProps } from 'react';
import { KontenTabelle } from '../KontenTabelle';
import type { KontoMitStand, Urlaubskonto } from '../../../services/urlaubskontoService';

const zeile = (
  mitarbeiterAktiv: boolean | null,
  vertreter: Partial<Urlaubskonto> = {},
): KontoMitStand => ({
  konto: {
    id: 'k-1',
    tenant_id: 't-1',
    user_id: 'u-1',
    mitarbeiter_name: 'Anna Aktiv',
    personalnummer: 'P-101',
    mitarbeiter_aktiv: mitarbeiterAktiv,
    vertreter_id: null,
    jahr: 2026,
    jahresanspruch_tage: 30,
    uebertrag_tage: 0,
    eintrittsdatum: null,
    austrittsdatum: null,
    verfallen_am: '2027-03-31',
    verreichte_tage_snapshot: null,
    notiz: null,
    ...vertreter,
  },
  stand: {
    jahr: 2026,
    jahresanspruch_tage: 30,
    anspruch_anteilig_tage: 30,
    uebertrag_tage: 0,
    bewegungen_tage: 0,
    uebertrag_verfallen: false,
    verfallen_am: '2027-03-31',
    verbraucht_tage: 12.5,
    verbleibend_tage: 17.5,
    gesamtkontingent_tage: 30,
  },
});

function html(ueberschrieben: Partial<ComponentProps<typeof KontenTabelle>> = {}) {
  return renderToStaticMarkup(
    <KontenTabelle
      jahr={2026}
      konten={[]}
      nameLookup={new Map()}
      resolveDisplayName={(eintrag) => eintrag.konto.mitarbeiter_name ?? eintrag.konto.user_id}
      editId={null}
      onStartEdit={vi.fn()}
      total={0}
      page={0}
      pageSize={20}
      sucheAktiv=""
      fehler={false}
      onPageChange={vi.fn()}
      onPageSizeChange={vi.fn()}
      {...ueberschrieben}
    />,
  );
}

describe('KontenTabelle', () => {
  it('nennt das Jahr in der Leerzeile, wenn noch nichts angelegt ist', () => {
    expect(html()).toContain('Noch keine Urlaubskonten für 2026 angelegt.');
  });

  it('rendert den Leer-Hinweis außerhalb der breiten Tabelle mit sticky left-0 (#312)', () => {
    const markup = html();
    expect(markup).toContain('data-testid="konten-leer-hinweis"');
    const hinweisIdx = markup.indexOf('data-testid="konten-leer-hinweis"');
    const tableEndIdx = markup.indexOf('</table>');
    expect(hinweisIdx).toBeGreaterThan(tableEndIdx);
    expect(markup.slice(hinweisIdx, hinweisIdx + 120)).toContain('sticky left-0');
  });

  it('lässt die Leerzeile weg, wenn über der Tabelle ein Ladefehler steht', () => {
    expect(html({ fehler: true })).not.toContain('Noch keine Urlaubskonten');
  });

  it('unterscheidet eine leere Trefferliste von „noch nichts angelegt“', () => {
    expect(html({ sucheAktiv: 'Anna' })).toContain(
      'Keine Urlaubskonten passend zu „Anna“ gefunden.',
    );
  });

  it('zeigt die Leiste nur bei Treffern und nennt den Umfang über alle Seiten', () => {
    expect(html()).not.toContain('konten-paging-bar');
    expect(html({ total: 311 })).toContain('Zeige 1–20 von 311 Konten');
  });

  it('beschriftet die Bearbeiten-Schaltfläche mit dem aufgelösten Namen (#123)', () => {
    expect(html({ konten: [zeile(true)], total: 1 })).toContain(
      'Urlaubskonto von Anna Aktiv bearbeiten',
    );
  });

  it('hebt nur die Zeile im Bearbeitungszustand hervor', () => {
    const konten = [zeile(true)];
    expect(html({ konten, total: 1, editId: 'k-1' })).toContain('bg-primary-50/40');
    expect(html({ konten, total: 1 })).not.toContain('bg-primary-50/40');
  });

  /** Erste Zelle des gerenderten Markups: Attribut für Attribut bis zum Tag-Ende. */
  function zelle(markup: string, tag: 'th' | 'td'): string {
    // Mit dem Leerzeichen, damit `<th` nicht schon im `<thead>` anschlägt.
    const start = markup.indexOf(`<${tag} `);
    if (start < 0) throw new Error(`Keine <${tag}>-Zelle im Markup`);
    const ende = markup.indexOf('>', start);
    return markup.slice(start, ende);
  }

  it('lässt die Namenszelle links kleben, deckend und im Ton der Zeile (#230)', () => {
    const markup = html({ konten: [zeile(true)], total: 1 });
    // Erstes td der Zeile: ohne deckende Fläche schiene der gescrollte Inhalt hindurch.
    expect(zelle(markup, 'td')).toContain('sticky left-0 z-10');
    expect(zelle(markup, 'td')).toContain('border-r border-ink-border bg-surface');
    expect(zelle(markup, 'td')).toContain('group-hover:bg-surface-canvas');
    // group auf der Zeile: sonst gilt der Hover-Ton der Zeile nicht für die Zelle.
    expect(markup).toContain('<tr class="group ');
  });

  it('tönt die klebende Namenszelle im Bearbeitungszustand wie die Zeile', () => {
    const konten = [zeile(true)];
    const markup = html({ konten, total: 1, editId: 'k-1' });
    expect(zelle(markup, 'td')).toContain('bg-gradient-to-r from-primary-50/40 to-primary-50/40');
    expect(zelle(markup, 'td')).not.toContain('group-hover:bg-surface-canvas');
  });

  it('hält den Kopf über den klebenden Namenszellen (#230)', () => {
    const markup = html({ konten: [zeile(true)], total: 1 });
    expect(zelle(markup, 'th')).toContain('sticky left-0 z-30');
    expect(zelle(markup, 'th')).toContain('bg-surface-sunken');
    expect(markup).toContain('<thead class="sticky top-0 z-20 bg-surface-sunken">');
  });

  it.each([
    [false, true],
    [true, false],
    [null, false],
  ] as const)('Ehemaligen-Hinweis bei mitarbeiter_aktiv=%s: %s', (aktiv, sichtbar) => {
    const markup = html({ konten: [zeile(aktiv)], total: 1 });
    expect(markup.includes('Ausgeschieden')).toBe(sichtbar);
  });

  // #222: Der Vertreter fehlt in der Auswahl der aktiven Mitarbeiter, die Liste
  // benennt ihn trotzdem – über die Felder der Antwort, nicht über die Auswahl.
  it('nennt einen ausgeschiedenen Vertreter mit Namen und Zusatz (#222)', () => {
    const markup = html({
      konten: [zeile(true, { vertreter_id: 'u-ben', vertreter_name: 'Ben Bande', vertreter_aktiv: false })],
      total: 1,
      nameLookup: new Map(),
    });
    expect(markup).toContain('Vertreter: Ben Bande');
    expect(markup).toContain('(ausgeschieden)');
    expect(markup).toContain('Der Vertreter ist ausgeschieden');
    // Das groß geschriebene „Ausgeschieden“ bleibt dem Kontoinhaber vorbehalten.
    expect(markup).not.toContain('Ausgeschieden');
  });

  it('unterscheidet den Zusatz des Vertreters vom Hinweis des ausgeschiedenen Kontoinhabers', () => {
    const markup = html({
      konten: [zeile(false, { vertreter_id: 'u-ben', vertreter_name: 'Ben Bande', vertreter_aktiv: false })],
      total: 1,
      nameLookup: new Map(),
    });
    expect(markup.match(/Ausgeschieden/g)).toHaveLength(1);
    expect(markup.match(/\(ausgeschieden\)/g)).toHaveLength(1);
  });

  it('nennt einen aktiven Vertreter ohne Zusatz', () => {
    const markup = html({
      konten: [zeile(true, { vertreter_id: 'u-nina', vertreter_name: 'Nina Neu', vertreter_aktiv: true })],
      total: 1,
      nameLookup: new Map(),
    });
    expect(markup).toContain('Vertreter: Nina Neu');
    expect(markup).not.toContain('ausgeschieden');
  });

  it('setzt für einen Vertreter ohne Stammsatz im Mandanten den Platzhalter, nie die Kennung', () => {
    const markup = html({
      konten: [zeile(true, { vertreter_id: 'u-fremd-1234', vertreter_name: null, vertreter_aktiv: null })],
      total: 1,
      nameLookup: new Map(),
    });
    expect(markup).toContain('Vertreter: Person nicht im Mandant');
    expect(markup).not.toContain('u-fremd-1234');
  });

  it('greift ohne Namensfelder in der Antwort auf die Auswahl der aktiven Mitarbeiter zurück', () => {
    const markup = html({
      konten: [zeile(true, { vertreter_id: 'u-ben' })],
      total: 1,
      nameLookup: new Map([['u-ben', 'Ben Bande']]),
    });
    expect(markup).toContain('Vertreter: Ben Bande');
    expect(markup).not.toContain('Ausgeschieden');
  });

  it('zeigt keine Vertreter-Zeile ohne Vertreter', () => {
    expect(html({ konten: [zeile(true)], total: 1 })).not.toContain('Vertreter:');
  });
});
