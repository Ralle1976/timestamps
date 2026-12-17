import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { PlanerMobileZoomFrame } from '../PlanerMobileZoomFrame';

describe('PlanerMobileZoomFrame (Mobile Zoom + Kompakt-Fokus)', () => {
  it('rendert 65% / 80% / 100% Zoom-Buttons und Kompakt-Fokus-Umschalter mit >= 44px Touch-Flächen', () => {
    const html = renderToStaticMarkup(
      <PlanerMobileZoomFrame>
        <div data-testid="inner-board">Planungstafel</div>
      </PlanerMobileZoomFrame>
    );

    expect(html).toContain('data-testid="planer-mobile-zoom-frame"');
    expect(html).toContain('data-zoom="100"');
    expect(html).toContain('data-compact-focus="false"');
    expect(html).toContain('data-testid="planer-zoom-65"');
    expect(html).toContain('data-testid="planer-zoom-80"');
    expect(html).toContain('data-testid="planer-zoom-100"');
    expect(html).toContain('data-testid="planer-kompakt-fokus-toggle"');
    expect(html).toContain('Kompakt-Fokus');
    expect(html).toContain('min-h-[44px]');
    expect(html).toContain('data-testid="inner-board"');
    expect(html).not.toContain('transform:scale(');
  });

  it('skaliert bei defaultZoom=65 und setzt Fokus-Text bei compactFocus=true', () => {
    const html = renderToStaticMarkup(
      <PlanerMobileZoomFrame defaultZoom={65} compactFocus>
        <div>Tafel-Inhalt</div>
      </PlanerMobileZoomFrame>
    );

    expect(html).toContain('data-zoom="65"');
    expect(html).toContain('data-compact-focus="true"');
    expect(html).toContain('transform:scale(0.65)');
    expect(html).toContain('Fokus beenden');
    expect(html).toContain('data-testid="planer-zoom-pan-hint"');
  });
});
