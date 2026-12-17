import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';

const { matrixProps, linkProps } = vi.hoisted(() => ({
  matrixProps: { current: null as Record<string, unknown> | null },
  linkProps: { current: null as Record<string, unknown> | null },
}));

vi.mock('react-router-dom', () => ({
  Link: (props: Record<string, unknown>) => {
    linkProps.current = props;
    return <a href={String(props.to)}>Vollständige Seite</a>;
  },
}));
vi.mock('../../urlaub/AbwesenheitsMatrix', () => ({
  AbwesenheitsMatrix: (props: Record<string, unknown>) => {
    matrixProps.current = props;
    return <div data-testid="matrix" />;
  },
}));

import FehlzeitenDrawer from '../workbench/FehlzeitenDrawer';

const schliessen = () => {};

describe('FehlzeitenDrawer', () => {
  it('stellt die Zeitachse auf den Zeitraum der Tafel und schont sie beim Sprung ins Urlaubskonto', () => {
    const html = renderToStaticMarkup(
      <FehlzeitenDrawer offen onClose={schliessen} horizont="zweiwochen" start="2026-12-07" />,
    );

    expect(matrixProps.current).toMatchObject({
      initialSpanne: '2w', initialAnchor: '2026-12-07', compactTitle: true,
    });
    // Neuer Tab: die Tafel bleibt mit ihrer angefangenen Zuweisung stehen
    expect(linkProps.current).toMatchObject({
      to: '/urlaubskonto', target: '_blank', rel: 'noopener noreferrer',
    });
    expect(html).toContain('aria-modal="true"');
    const id = /aria-labelledby="([^"]+)"/.exec(html)?.[1];
    expect(id).toBeTruthy();
    expect(html).toContain(`<h2 id="${id}"`);
  });

  it.each([
    ['woche', '1w'],
    ['monat', 'monat'],
    ['quartal', 'monat'],
  ] as const)('übersetzt den Horizont %s in die Spanne %s', (horizont, spanne) => {
    renderToStaticMarkup(
      <FehlzeitenDrawer offen onClose={schliessen} horizont={horizont} start="2026-03-02" />,
    );
    expect(matrixProps.current).toMatchObject({ initialSpanne: spanne, initialAnchor: '2026-03-02' });
  });

  it('rendert geschlossen nichts', () => {
    expect(
      renderToStaticMarkup(
        <FehlzeitenDrawer offen={false} onClose={schliessen} horizont="woche" start="2026-12-07" />,
      ),
    ).toBe('');
  });
});
