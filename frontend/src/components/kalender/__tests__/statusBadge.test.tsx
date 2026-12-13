/**
 * Status-Badge der Matrix: Farbe allein reicht nicht — Icon und Text
 * muessen im Markup stehen, die Export-Sperre muss als Text erscheinen.
 */
import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { StatusBadge, ExportSperreBadge } from '../StatusBadge';

describe('StatusBadge', () => {
  it('zeigt Label und Icon statt nur Farbe', () => {
    const html = renderToStaticMarkup(<StatusBadge status="fehlt" />);
    expect(html).toContain('Fehlbuchung');
    expect(html).toContain('svg');
    expect(html).toContain('bg-red-50');
  });

  it('zeigt die Export-Sperre als Text', () => {
    const html = renderToStaticMarkup(<StatusBadge status="vollstaendig" exportGesperrt />);
    expect(html).toContain('Export gesperrt');
  });

  it('kompakt nennt die Kurzform und blendet sie nur visuell aus', () => {
    const html = renderToStaticMarkup(<StatusBadge status="abwesend" kompakt />);
    expect(html).toContain('Abwes.');
    expect(html).toContain('sr-only');
  });
});

describe('ExportSperreBadge', () => {
  it('nennt den Grund im title', () => {
    const html = renderToStaticMarkup(
      <ExportSperreBadge grund="Offener Korrekturantrag zu einem Eintrag des Tages" />
    );
    expect(html).toContain('Offener Korrekturantrag');
    expect(html).toContain('Export gesperrt');
  });
});
