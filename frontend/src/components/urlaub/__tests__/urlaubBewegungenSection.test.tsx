import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { UrlaubBewegungenSection, UrlaubBewegungenTabelle } from '../UrlaubBewegungenSection';

/** Die vier Eingabefelder des Ledger-Formulars: Beschriftung, ID, Element. */
const FELDER = [
  ['Vorgangsart', 'urlaub-bewegung-vorgangsart', 'select'],
  ['Tage (+/-)', 'urlaub-bewegung-tage', 'input'],
  ['Gültig am', 'urlaub-bewegung-gueltig-am', 'input'],
  ['Begründung *', 'urlaub-bewegung-grund', 'input'],
] as const;

function escapeRegExp(wert: string): string {
  return wert.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

describe('UrlaubBewegungenSection: Ledger-Formular', () => {
  // canBook und ein Mitarbeiter: Das Formular wird gerendert. Läden (useEffect)
  // laufen im statischen Markup nicht, die Dienste bleiben ungenutzt.
  const html = renderToStaticMarkup(
    <UrlaubBewegungenSection jahr={2026} mitarbeiter={[{ id: 'u-1', name: 'Anna Aktiv' }]} canBook />,
  );

  it.each(FELDER)('„%s“ ist mit seinem Feld verknüpft', (text, id, element) => {
    expect(html).toMatch(new RegExp(`<label[^>]*\\bfor="${id}"[^>]*>${escapeRegExp(text)}</label>`));
    expect(html).toMatch(new RegExp(`<${element}\\b[^>]*\\bid="${id}"`));
  });

  it('verwendet jede Feld-ID genau einmal', () => {
    for (const [, id] of FELDER) {
      expect(html.split(`id="${id}"`).length - 1).toBe(1);
    }
  });

  it('startet ohne vorbelegten Buchungsbetrag (#104)', () => {
    expect(html).toMatch(/id="urlaub-bewegung-tage"[^>]*value=""/);
    expect(html).not.toContain('value="2.0"');
  });

  it('kennzeichnet Mitarbeiter ohne Urlaubskonto und warnt vor Buchung (#274)', () => {
    const ohneKontoHtml = renderToStaticMarkup(
      <UrlaubBewegungenSection
        jahr={2026}
        mitarbeiter={[
          { id: 'u-1', name: 'Tom Teilzeit' },
          { id: 'u-2', name: 'Nina Neu' },
        ]}
        canBook
        kontoUserIds={new Set(['u-2'])}
      />,
    );
    expect(ohneKontoHtml).toContain('Tom Teilzeit (kein Konto)');
    expect(ohneKontoHtml).toContain('>Nina Neu</option>');
    expect(ohneKontoHtml).toContain('Kein Urlaubskonto');
    expect(ohneKontoHtml).toContain('Für Tom Teilzeit ist im Jahr 2026 kein Urlaubskonto vorhanden.');
  });

  it('zeigt ohne vollständige Kontenmenge keine Konto-Warnung auf Verdacht (#274)', () => {
    expect(html).not.toContain('(kein Konto)');
    expect(html).not.toContain('Kein Urlaubskonto');
  });
});

describe('UrlaubBewegungenTabelle (#273)', () => {
  const noop = vi.fn();

  it('trennt Ladefehler vom Leerzustand und zeigt bei Ladefehler keine leere Jahreszeile', () => {
    const fehlerHtml = renderToStaticMarkup(
      <UrlaubBewegungenTabelle
        jahr={2026}
        rows={[]}
        loading={false}
        ladeFehler="HTTP 500"
        canBook
        stornoId={null}
        stornoGrund=""
        onStartStorno={noop}
        onCancelStorno={noop}
        onStornoGrundChange={noop}
        onConfirmStorno={noop}
      />,
    );
    expect(fehlerHtml).toBe('');
    expect(fehlerHtml).not.toContain('Keine Kontobewegungen im Jahr 2026.');

    const leerHtml = renderToStaticMarkup(
      <UrlaubBewegungenTabelle
        jahr={2026}
        rows={[]}
        loading={false}
        ladeFehler={null}
        canBook
        stornoId={null}
        stornoGrund=""
        onStartStorno={noop}
        onCancelStorno={noop}
        onStornoGrundChange={noop}
        onConfirmStorno={noop}
      />,
    );
    expect(leerHtml).toContain('Keine Kontobewegungen im Jahr 2026.');
  });
});
