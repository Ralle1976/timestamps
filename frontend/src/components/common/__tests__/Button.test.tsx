import { renderToStaticMarkup } from 'react-dom/server';
import { ChevronRight, RefreshCw } from 'lucide-react';
import { describe, expect, it } from 'vitest';
import { I18nProvider } from '../../../i18n';
import { Button } from '../Button';
import { Chip } from '../Chip';

describe('Button Ladezustand (#277)', () => {
  it('tauscht ein eigenes Fuehrungs-Symbol gegen den Spinner aus statt beide zu rendern', () => {
    const ruhend = renderToStaticMarkup(
      <Button size="sm">
        <RefreshCw className="mr-1 h-4 w-4 text-primary-ink" aria-hidden="true" />
        Integrität prüfen
      </Button>
    );
    const ladend = renderToStaticMarkup(
      <Button size="sm" isLoading>
        <RefreshCw className="mr-1 h-4 w-4 text-primary-ink" aria-hidden="true" />
        Integrität prüfen
      </Button>
    );

    expect(ruhend.match(/<svg /g)).toHaveLength(1);
    expect(ladend.match(/<svg /g)).toHaveLength(1);
    expect(ladend).toContain('animate-spin');
    expect(ladend).toContain('mr-1 h-4 w-4');
    expect(ladend).not.toContain('lucide-refresh-cw');
    expect(ladend).toContain('Integrität prüfen');
    expect(ladend).toContain('disabled=""');
  });

  it('zeigt bei reinem Text-Button weiterhin den Standard-Spinner vor dem Text', () => {
    const html = renderToStaticMarkup(<Button isLoading>Speichern</Button>);

    expect(html.match(/<svg /g)).toHaveLength(1);
    expect(html).toContain('animate-spin -ms-1 me-2 h-4 w-4');
    expect(html).toContain('Speichern');
  });

  it('tauscht auch nachgestellte oder in Fragmenten gewrappte Symbole ohne Doppelsymbol', () => {
    const nachgestellt = renderToStaticMarkup(
      <Button isLoading>
        Weiter
        <ChevronRight className="ms-1.5 h-4 w-4" aria-hidden="true" />
      </Button>
    );
    const fragment = renderToStaticMarkup(
      <Button isLoading>
        <>
          <RefreshCw className="me-1.5 h-3.5 w-3.5" aria-hidden="true" />
          Aktualisieren
        </>
      </Button>
    );

    expect(nachgestellt.match(/<svg /g)).toHaveLength(1);
    expect(nachgestellt).toContain('ms-1.5 h-4 w-4');
    expect(nachgestellt).toContain('Weiter');

    expect(fragment.match(/<svg /g)).toHaveLength(1);
    expect(fragment).toContain('me-1.5 h-3.5 w-3.5');
    expect(fragment).toContain('Aktualisieren');
  });

  it('behaelt reine Text-Spans bei und verschluckt keine Beschriftung', () => {
    const html = renderToStaticMarkup(
      <Button isLoading>
        <span>Speichern</span>
      </Button>
    );

    expect(html.match(/<svg /g)).toHaveLength(1);
    expect(html).toContain('<span>Speichern</span>');
  });

  it('isoliert Text-Laeufe in Button und Chip per bdi dir="auto" nur im RTL-Modus (#276)', () => {
    const ltrBtn = renderToStaticMarkup(
      <I18nProvider initialLocale="de">
        <Button>30 Tage zurück</Button>
      </I18nProvider>
    );
    expect(ltrBtn).not.toContain('<bdi');

    const rtlBtn = renderToStaticMarkup(
      <I18nProvider initialLocale="ar">
        <Button>
          <ChevronRight className="ms-1.5 h-4 w-4" aria-hidden="true" />
          Spalten ({2})
        </Button>
      </I18nProvider>
    );
    expect(rtlBtn).toContain('<bdi dir="auto">Spalten (2)</bdi>');

    const rtlChip = renderToStaticMarkup(
      <I18nProvider initialLocale="ar">
        <Chip aktiv={false}>30 Tage vor</Chip>
      </I18nProvider>
    );
    expect(rtlChip).toContain('<bdi dir="auto">30 Tage vor</bdi>');
  });
});
