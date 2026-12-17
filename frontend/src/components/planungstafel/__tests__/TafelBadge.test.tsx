import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import TafelBadge from '../workbench/TafelBadge';

describe('Badge eines Tafel-Hinweises (Slice 2)', () => {
  it('zeigt im Chip Icon, Symbol und ausgeschriebenen Grund — hart in Rot', () => {
    const html = renderToStaticMarkup(
      <TafelBadge badge={{ typ: 'qualifikation', text: 'Bedienpflicht fehlt', hart: true }} mitText />,
    );
    expect(html).toContain('data-testid="planer-badge-qualifikation"');
    expect(html).toContain('text-danger-600');
    expect(html).toContain('Bedienpflicht fehlt');
    expect(html).toContain('<svg');
    expect(html).toContain('>Q<');
    expect(html).not.toContain('role="img"');
  });

  it('zeigt weiche Badges in der Farbe der Unterlast — nicht in Rot', () => {
    const html = renderToStaticMarkup(
      <TafelBadge badge={{ typ: 'wegezeit', text: 'Wegezeit knapp', hart: false }} mitText />,
    );
    expect(html).toContain('data-testid="planer-badge-wegezeit"');
    expect(html).toContain('text-plan-under');
    expect(html).not.toContain('text-danger-600');
    expect(html).toContain('>W<');
  });

  it('trägt im Band (ohne Text) den ausgeschriebenen Grund im aria-label', () => {
    const text = 'Einsatz liegt drei Tage vor dem bestätigten Horizont';
    const html = renderToStaticMarkup(
      <TafelBadge badge={{ typ: 'horizont', text, hart: false }} mitText={false} />,
    );
    expect(html).toContain('data-testid="planer-badge-horizont"');
    expect(html).toContain('role="img"');
    expect(html).toContain(`aria-label="${text}"`);
    expect(html).toContain(`title="${text}"`);
    expect(html).toContain('>H<');
    // Das Label des Typs steht im Band nicht — es wäre zu breit.
    expect(html).not.toContain('Außerhalb des Horizonts');
  });
});